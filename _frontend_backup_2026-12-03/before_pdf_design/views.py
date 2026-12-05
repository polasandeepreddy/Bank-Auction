from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import UserCreationForm
from reportlab.pdfgen import canvas
from django.urls import reverse
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q, Count
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.core.mail import send_mail
from django.http import HttpResponse
from reportlab.lib.pagesizes import letter
from reportlab.platypus import *
from reportlab.lib import colors
from reportlab.lib.styles import *
from django.core.cache import cache
from django.utils.html import escape
import os
import time
import random
import secrets
import json
from django.core.mail import send_mail, BadHeaderError
import logging
from django.conf import settings
from .models import *
from .forms import *
from .templatetags.custom_filters import indian_currency
import pandas as pd
from io import BytesIO
from django.http import JsonResponse
from django.utils.timezone import make_naive
from django.contrib import messages
from django.contrib.auth.models import User

def is_admin(user):
    return user.is_staff

SORT_OPTIONS = {
    'newest': ('-created_at', 'Most Recent'),
    'ending': ('Auction_end_date', 'Auction date: soonest'),
    'price_asc': ('Reserve_price', 'Price: low to high'),
    'price_desc': ('-Reserve_price', 'Price: high to low'),
}

PAGE_SIZE = 12

BUDGET_STEPS = [0, 500000, 1000000, 2500000, 5000000, 7500000, 10000000, 20000000,
                50000000, 100000000, 250000000, 500000000, 1000000000, 5000000000, 10000000000]

# Property-type headings in the filter panel, matched against words in the
# category name. Checked in this order, so "Farm House" counts as agricultural.
TYPE_WORDS = {
    'Agricultural': ('agri', 'farm'),
    'Industrial': ('industr', 'factory', 'shed', 'warehouse'),
    'Commercial': ('commer', 'shop', 'office', 'showroom'),
    'Residential': ('resid', 'flat', 'house', 'villa', 'apartment', 'bungalow'),
}
TYPE_ORDER = ('Residential', 'Commercial', 'Industrial', 'Agricultural', 'Other')


def _type_groups(categories, selected):
    groups = {name: [] for name in TYPE_ORDER}
    for category in categories:
        title = category.Property_Title.lower()
        name = next((group for group, words in TYPE_WORDS.items()
                     if any(word in title for word in words)), 'Other')
        groups[name].append(category)
    return [{'name': name, 'items': items,
             'open': any(str(item.pk) == selected for item in items)}
            for name, items in groups.items()]


def _budget_options(*chosen):
    """(amount, label) pairs, including any custom amount already in the URL."""
    amounts = set(BUDGET_STEPS)
    amounts.update(value for value in chosen if value is not None and value >= 0)
    options = []
    for amount in sorted(amounts):
        number = float(amount)
        if number >= 10000000:
            label = f'\u20b9 {number / 10000000:,.10g} Cr'
        elif number >= 100000:
            label = f'\u20b9 {number / 100000:.10g} L'
        else:
            label = f'\u20b9 {number:,.10g}'
        options.append((amount, label))
    return options



def _status_filter(queryset, status):
    now = timezone.now()
    if status == 'live':
        return queryset.filter(Auction_start_date__lte=now, Auction_end_date__gte=now)
    if status == 'upcoming':
        return queryset.filter(Auction_start_date__gt=now)
    if status == 'open':
        return queryset.filter(Auction_end_date__gte=now)
    if status == 'closed':
        return queryset.filter(Auction_end_date__lt=now)
    return queryset


def _text_filter(queryset, text):
    return queryset.filter(
        Q(Title__icontains=text) |
        Q(Location__icontains=text) |
        Q(City__icontains=text) |
        Q(State__icontains=text) |
        Q(Auction_id__icontains=text) |
        Q(Bank__Name__icontains=text) |
        Q(Property_Title__Property_Title__icontains=text)
    )


def _explore(request):
    """Shared listing page: search, filters, sorting and incremental loading."""
    params = request.GET
    form = AdvancedSearchForm(params or None)
    properties = Property.objects.select_related('Bank', 'Property_Title')

    query = (params.get('q') or params.get('query') or '').strip()
    if query:
        properties = _text_filter(properties, query)

    if form.is_bound:
        form.is_valid()  # invalid fields are dropped, valid ones still apply
        data = form.cleaned_data
        if data.get('location'):
            location = data['location']
            properties = properties.filter(
                Q(Location__icontains=location) |
                Q(City__icontains=location) |
                Q(State__icontains=location)
            )
        if data.get('bank'):
            properties = properties.filter(Bank=data['bank'])
        if data.get('category'):
            properties = properties.filter(Property_Title=data['category'])
        if data.get('from_date'):
            properties = properties.filter(Auction_start_date__date__gte=data['from_date'])
        if data.get('to_date'):
            properties = properties.filter(Auction_start_date__date__lte=data['to_date'])
        if data.get('min_price') is not None:
            properties = properties.filter(Reserve_price__gte=data['min_price'])
        if data.get('max_price') is not None:
            properties = properties.filter(Reserve_price__lte=data['max_price'])

    state = params.get('state', '').strip()
    if state:
        properties = properties.filter(State__iexact=state)
    city = params.get('city', '').strip()
    if city:
        properties = properties.filter(City__icontains=city)
    pin = params.get('pin', '').strip()
    if pin:
        properties = properties.filter(Pin_code__startswith=pin)
    possession = params.get('possession', '')
    if possession in dict(Property.POSSESSION_CHOICES):
        properties = properties.filter(Possession_type=possession)

    loan = params.get('loan', '')
    if loan in ('yes', 'no'):
        properties = properties.filter(Loan_available=(loan == 'yes'))

    status = params.get('status', '')
    properties = _status_filter(properties, status)

    sort = params.get('sort', 'newest')
    if sort not in SORT_OPTIONS:
        sort = 'newest'
    properties = properties.order_by(SORT_OPTIONS[sort][0], '-id')

    paginator = Paginator(properties, PAGE_SIZE)
    page_obj = paginator.get_page(params.get('page'))

    if params.get('partial'):
        response = render(request, 'properties/_rows.html', {'properties': page_obj})
        response['X-Next-Page'] = str(page_obj.next_page_number()) if page_obj.has_next() else ''
        return response

    everything = Property.objects.order_by()
    categories = Category.objects.annotate(total=Count('properties')).order_by('Property_Title')
    cleaned = getattr(form, 'cleaned_data', {})
    low, high = cleaned.get('min_price'), cleaned.get('max_price')
    options = _budget_options(low, high)
    return render(request, 'properties/advanced_search.html', {
        'budget_options': options,
        'budget_min': options[0][0] if low is None else low,
        'budget_max': options[-1][0] if high is None else high,
        'loan': loan,
        'form': form,
        'properties': page_obj,
        'total_results': paginator.count,
        'states': everything.values_list('State', flat=True).distinct().order_by('State'),
        'cities': everything.values_list('City', flat=True).distinct().order_by('City'),
        'localities': everything.values_list('Location', flat=True).distinct().order_by('Location'),
        'type_groups': _type_groups(categories, params.get('category', '')),
        'state': state,
        'city': city,
        'pin': pin,
        'possession': possession,
        'query': query,
        'status': status,
        'sort': sort,
        'sort_options': [(key, value[1]) for key, value in SORT_OPTIONS.items()],
    })


def home(request):
    """Landing page built entirely from live database figures."""
    base = Property.objects.select_related('Bank', 'Property_Title')
    open_listings = _status_filter(base, 'open')

    paginator = Paginator(base.order_by('-created_at', '-id'), PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get('page'))

    if request.GET.get('partial'):
        response = render(request, 'properties/_deals.html', {'properties': page_obj})
        response['X-Next-Page'] = str(page_obj.next_page_number()) if page_obj.has_next() else ''
        return response

    context = {
        'properties': page_obj,
        'ending_soon': open_listings.order_by('Auction_end_date')[:8],
        'categories': Category.objects.annotate(total=Count('properties')).order_by('-total'),
        'cities': (Property.objects.order_by().values('City')
                   .annotate(total=Count('id')).order_by('-total')[:8]),
        'banks': Bank.objects.all()[:50],
        'stats': {
            'total': Property.objects.count(),
            'open': open_listings.count(),
            'cities': Property.objects.order_by().values('City').distinct().count(),
            'banks': Bank.objects.count(),
        },
        'gold_count': GoldAuction.objects.count(),
    }
    return render(request, 'properties/home.html', context)

@login_required
def property_detail(request, pk):
    property = get_object_or_404(
        Property.objects.select_related('Bank', 'Property_Title'), pk=pk)
    similar = (Property.objects.select_related('Bank', 'Property_Title')
               .filter(Q(City__iexact=property.City) | Q(Property_Title=property.Property_Title))
               .exclude(pk=property.pk)
               .order_by('-Auction_end_date')[:3])
    return render(request, 'properties/property_detail.html',
                  {'property': property, 'similar': similar})

def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)

            next_url = request.POST.get('next', '')
            if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()},
                    require_https=request.is_secure()):
                return redirect(next_url)

            if user.is_staff:  # Redirect admin to the admin panel
                return redirect('/admin/')  # Django's built-in admin panel
            else:
                return redirect('home')  # Regular user goes to home page
        else:
            return render(request, 'properties/login.html', {'error': 'Invalid credentials'})

    return render(request, 'properties/login.html')

@login_required
def logout_view(request):
    logout(request)
    return redirect('home')

def signup_view(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)  # Don't save yet
            user.set_password(form.cleaned_data["password1"])  # Hash password
            user.save()  # Now save the user
            messages.success(request, "Account created successfully! You can now log in.")
            return redirect('login')  # Ensure 'login' is a valid URL name
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = SignUpForm()

    return render(request, 'properties/signup.html', {'form': form})

@user_passes_test(is_admin)
def add_property(request):
    if request.method == 'POST':
        form = PropertyForm(request.POST, request.FILES)
        if form.is_valid():
            property = form.save(commit=False)
            property.created_by = request.user
            property.save()
            return redirect('home')
    else:
        form = PropertyForm()
    return render(request, 'properties/add_property.html', {'form': form})

@user_passes_test(is_admin)
def update_property(request, pk):
    property = get_object_or_404(Property, pk=pk)
    if request.method == 'POST':
        form = PropertyForm(request.POST, request.FILES, instance=property)
        if form.is_valid():
            form.save()
            return redirect('home')
    else:
        form = PropertyForm(instance=property)
    return render(request, 'properties/add_property.html', {'form': form, 'property': property})

@user_passes_test(is_admin)
def delete_property(request):
    """Opening the page only asks for confirmation; nothing is removed without the button."""
    property_id = (request.POST if request.method == 'POST' else request.GET).get('t1', '')
    item = None
    message = ''
    if property_id:
        if property_id.isdecimal() and len(property_id) < 18:
            item = Property.objects.filter(pk=property_id).first()
        if item is None:
            message = 'Property not found.'
        elif request.method == 'POST':
            item.delete()
            item, message = None, 'Property deleted successfully!'
    return render(request, 'properties/delete_property.html', {'property': item, 'property_id': property_id, 'message': message})

@user_passes_test(is_admin)
def add_bank(request):
    if request.method == 'POST':
        form = BankForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('home')
    else:
        form = BankForm()
    return render(request, 'properties/add_bank.html', {'form': form})

def search_property(request):
    if request.GET.get('category') == 'gold':
        return redirect(f"{reverse('home_gold_auction')}?{request.GET.urlencode()}")
    return _explore(request)

def advanced_search(request):
    if request.GET.get('category') == 'gold':
        return redirect('home_gold_auction')
    return _explore(request)


def _card_payload(item):
    """Public card fields only. Detail-page fields stay behind login."""
    return {
        'id': item.pk,
        'title': item.Title,
        'auction_id': item.Auction_id,
        'city': item.City,
        'state': item.State,
        'bank': item.Bank.Name,
        'category': item.Property_Title.Property_Title,
        'reserve': float(item.Reserve_price),
        'reserve_label': str(indian_currency(item.Reserve_price)),
        'emd': float(item.EMD_amount),
        'emd_label': str(indian_currency(item.EMD_amount)),
        'start': item.Auction_start_date.isoformat(),
        'end': item.Auction_end_date.isoformat(),
        'image': item.card_image,
        'url': item.get_absolute_url(),
    }


def api_suggest(request):
    text = request.GET.get('q', '').strip()[:60]
    if len(text) < 2:
        return JsonResponse({'results': []})
    found = _text_filter(
        Property.objects.select_related('Bank', 'Property_Title'), text)[:6]
    return JsonResponse({'results': [_card_payload(item) for item in found]})


def api_listings(request):
    ids = [int(part) for part in request.GET.get('ids', '').split(',')[:48]
           if part.isdecimal() and len(part) < 12]
    found = {item.pk: item for item in Property.objects.select_related(
        'Bank', 'Property_Title').filter(pk__in=ids)}
    return JsonResponse({'results': [_card_payload(found[i]) for i in ids if i in found]})


@login_required
def api_ping(request):
    """Keeps an active session alive from the inactivity warning."""
    return HttpResponse(status=204)


def watchlist(request):
    return render(request, 'properties/watchlist.html')


def compare(request):
    return render(request, 'properties/compare.html')

def about(request):
    return render(request, 'about.html')

def privacy(request):
    return render(request, 'privacy.html')

def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data['name']
            email = form.cleaned_data['email']
            message = form.cleaned_data['message']

            try:
                send_mail(
                    f'Support Request from {name}',
                    f"Name: {name}\nEmail: {email}\n\nMessage:\n{message}",
                    settings.EMAIL_HOST_USER,  # Uses Django settings
                    ['bankauction.info@gmail.com'],  # Your recipient email
                    fail_silently=False,
                )
                messages.success(request, "Your message has been sent successfully!")
                return redirect(reverse('contact_success'))
            except BadHeaderError:
                messages.error(request, "Invalid email header found.")
            except Exception as e:
                messages.error(request, f"Error sending email: {str(e)}")
            return redirect('contact')

    else:
        form = ContactForm()
    return render(request, 'properties/contact.html', {'form': form})

def contact_success(request):
    return render(request, 'properties/contact_success.html')

def indian_currency_format(number):
    try:
        number = float(number)
        s = f"{number:,.2f}"
        # Reformat to Indian style
        parts = s.split(".")
        integer = parts[0].replace(",", "")
        decimal = parts[1]

        if len(integer) <= 3:
            return f"{integer}.{decimal}"

        last3 = integer[-3:]
        rest = integer[:-3]
        rest = ",".join([rest[max(i - 2, 0):i] for i in range(len(rest), 0, -2)][::-1])
        return f"{rest},{last3}.{decimal}" if rest else f"{last3}.{decimal}"
    except:
        return number

def download_property_pdf(request, property_id):
    property = get_object_or_404(Property, pk=property_id)
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="property_{property.Auction_id}.pdf"'
    pdf = SimpleDocTemplate(response, pagesize=letter)
    elements = []
    styles = getSampleStyleSheet()

    # Convert datetime to naive
    auction_start_naive = make_naive(property.Auction_start_date)
    auction_end_naive = make_naive(property.Auction_end_date)

    entered_auction_start = auction_start_naive.strftime('%d-%m-%Y %I:%M %p')
    entered_auction_end = auction_end_naive.strftime('%d-%m-%Y %I:%M %p')

    # Text typed by staff is escaped: "<" or "&" would otherwise break the PDF.
    def text(value):
        return Paragraph(escape(value), styles["Normal"])

    increment = ('NA' if property.Bid_increment is None
                 else f"Rs. {indian_currency_format(property.Bid_increment)}")

    data = [
        ['Field', 'Details'],
        ['Auction ID', property.Auction_id],
        ['Title', text(property.Title)],
        ['Location', text(f"{property.Location}, {property.City}, {property.State}")],
        ['Reserve Price', f"Rs. {indian_currency_format(property.Reserve_price)}"],
        ['EMD Amount', f"Rs. {indian_currency_format(property.EMD_amount)}"],
        ['Bid Increment', increment],
        ['Auction Start Date', entered_auction_start],
        ['Auction End Date', entered_auction_end],
    ]
    
    table = Table(data, colWidths=[150, 350])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))

    elements.append(table)
    # The description sits below the table so a long one can run onto more pages.
    elements.append(Spacer(1, 18))
    elements.append(Paragraph('Description', styles["Heading2"]))
    for line in (property.Description or 'N/A').splitlines():
        elements.append(text(line) if line.strip() else Spacer(1, 8))
    pdf.build(elements)
    return response

def download_search_results(request):
    query = request.GET.get('query', '').strip()  # Get search query and strip whitespace

    # Fetch matching properties based on query
    properties = Property.objects.all()
    if query:
        properties = properties.filter(
            Q(Title__icontains=query) | Q(City__icontains=query) | Q(State__icontains=query)
        )

    if not properties.exists():
        return HttpResponse("No data available for download.", content_type="text/plain")

    # Fetch related Bank details
    bank_details = Bank.objects.filter(Name__icontains=query)  # Adjust based on your model

    # Convert property queryset to list of dictionaries
    property_data = list(properties.values(
        'Auction_id', 'Title', 'Bank__Name', 'Location', 'City', 'State',
        'Amount', 'Reserve_price', 'EMD_amount', 'Bid_increment',
        'EMD_submission_date', 'Auction_start_date', 'Auction_end_date', 'Description'
    ))

    # Convert bank queryset to list of dictionaries
    bank_data = list(bank_details.values("Name", "Branch", "IFSC"))

    # Convert both to DataFrame
    property_df = pd.DataFrame(property_data)
    bank_df = pd.DataFrame(bank_data)

    # Handle missing values
    property_df.fillna('', inplace=True)
    bank_df.fillna('', inplace=True)

    # Convert date fields to a readable format
    date_fields = ['Auction_start_date', 'Auction_end_date', 'EMD_submission_date']
    for field in date_fields:
        if field in property_df.columns:
            property_df[field] = pd.to_datetime(property_df[field], errors='coerce').dt.strftime('%d-%m-%Y, %I:%M %p')

    # Create Excel response
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="search_results.xlsx"'

    # Text beginning with "=" must stay text, not run as a formula.
    with pd.ExcelWriter(response, engine='xlsxwriter',
                        engine_kwargs={'options': {'strings_to_formulas': False}}) as writer:
        property_df.to_excel(writer, sheet_name='Properties', index=False)
        bank_df.to_excel(writer, sheet_name='Banks', index=False)

        # Adjust column width
        writer.sheets['Properties'].set_column('A:Z', 30)
        writer.sheets['Banks'].set_column('A:C', 30)

    return response

def download_auction_pdf(request, auction_id):
    # Fetch the GoldAuction object based on auction_id
    auction = get_object_or_404(GoldAuction, pk=auction_id)

    # Create the PDF response
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="auction_{auction.id}_details.pdf"'
    pdf = SimpleDocTemplate(response, pagesize=letter)

    elements = []
    styles = getSampleStyleSheet()

    # Title of the document
    title = Paragraph(f'Gold Auction Details for Auction #{auction.id}', styles["Title"])
    elements.append(title)
    
    # Create data for the table
    data = [
        ['Field', 'Details'],
        ['Application/Region', auction.appl_apac],
        ['Party Name', auction.party_name or "Not Available"],
        ['Item', auction.item],
        ['Gross Weight (kg)', f"{auction.gross_wgt:.2f}"],
        ['State', auction.state],
        ['Sub-Location', auction.sub_location],
        ['Branch Name', auction.branch_name],
        ['Auction Date', auction.auction_date.strftime('%Y-%m-%d %H:%M')],
    ]
    
    # Create the table
    table = Table(data, colWidths=[150, 350])
    table.setStyle(TableStyle([ 
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, -1), (0, 0), 'CENTER'),  # Center-align only the first column (Field)
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),    # Left-align the second column (Details)
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    
    elements.append(table)

    # Build the PDF
    pdf.build(elements)
    return response

def goldauction_detail(request, pk):
    auction = get_object_or_404(GoldAuction, pk=pk)
    return render(request, 'properties/goldauction_detail.html', {'auction': auction})

def home_gold_auction(request):
    properties = GoldAuction.objects.select_related('item').order_by('-auction_date')
    return render(request, 'properties/home_GoldAuction.html', {
        'properties': properties,
        'today': timezone.localdate(),
        'states': sorted({p.state for p in properties}),
    })

def gold_auction_view(request):
    properties = GoldAuction.objects.all()
    return render(request, 'properties/gold_auction.html')

def gold_auction_data(request):
    auctions = GoldAuction.objects.values(
        'appl_apac', 'party_name', 'item__item_title', 'gross_wgt', 'state', 
        'sub_location', 'branch_name', 'auction_date'
    )
    
    data = {'properties': list(auctions)}
    return JsonResponse(data)

def gold_auction_list(request):
    auctions = GoldAuction.objects.all()
    return render(request, 'properties/home_GoldAuction.html', {'auctions': auctions})

def dashboard(request):
    return render(request, 'properties/dashboard.html')

def profile(request):
    return render(request, 'properties/profile.html')

def faqs_view(request):
    return render(request, 'properties/faqs.html') 

OTP_LIFETIME = 10 * 60      # seconds a code stays valid
OTP_MAX_TRIES = 5           # wrong entries before a code is cancelled
OTP_MAX_CODES = 5           # codes per email address in one hour


def forgot_password(request):
    if request.method == 'POST':
        form = ForgotPasswordForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            try:
                user = User.objects.get(email=email)
                counter = f'otp-sent:{user.pk}'
                cache.add(counter, 0, 60 * 60)
                if cache.incr(counter) > OTP_MAX_CODES:
                    messages.error(request, "Too many codes requested. Please try again in an hour.")
                    return render(request, 'properties/forgot_password.html', {'form': form})
                otp = str(secrets.randbelow(900000) + 100000)
                request.session.pop('reset_user_email', None)
                request.session['reset_email'] = email
                request.session['reset_otp'] = otp
                request.session['otp_timestamp'] = time.time()
                request.session['otp_tries'] = 0

                send_mail(
                    'Your OTP for Password Reset',
                    f'Your OTP is {otp}',
                    'bankauction.info@gmail.com',
                    [email],
                )

                messages.success(request, f"OTP sent to {email}")
                return redirect('verify_otp')
            except User.DoesNotExist:
                messages.error(request, "Email not registered.")
        else:
            messages.error(request, "Please enter a valid email.")
    else:
        form = ForgotPasswordForm()
    return render(request, 'properties/forgot_password.html', {'form': form})

def verify_otp(request):
    if request.method == 'POST':
        entered_otp = ''.join([
            request.POST.get('otp1', ''),
            request.POST.get('otp2', ''),
            request.POST.get('otp3', ''),
            request.POST.get('otp4', ''),
            request.POST.get('otp5', ''),
            request.POST.get('otp6', '')
        ])
        session_otp = request.session.get('reset_otp')
        email = request.session.get('reset_email')

        age = time.time() - request.session.get('otp_timestamp', 0)
        if not session_otp or not email or age > OTP_LIFETIME:
            request.session.pop('reset_otp', None)
            messages.error(request, "This code has expired. Please request a new one.")
            return redirect('forgot_password')

        if secrets.compare_digest(entered_otp.encode(), session_otp.encode()):
            request.session.pop('reset_otp')  # each code works once
            request.session['reset_user_email'] = email
            return redirect('reset_password')  # Make sure this URL exists

        tries = request.session.get('otp_tries', 0) + 1
        request.session['otp_tries'] = tries
        if tries >= OTP_MAX_TRIES:
            request.session.pop('reset_otp')
            messages.error(request, "Too many wrong attempts. Please request a new code.")
            return redirect('forgot_password')
        messages.error(request, f"Invalid OTP. {OTP_MAX_TRIES - tries} attempts left.")

    return render(request, 'properties/verify_otp.html')

def reset_password(request):
    email = request.session.get('reset_user_email')  # this now matches the verified email

    if not email:
        messages.error(request, "Session expired or email not found. Please try again.")
        return redirect('forgot_password')

    if request.method == 'POST':
        form = ResetPasswordForm(request.POST)
        if form.is_valid():
            password = form.cleaned_data['new_password1']
            try:
                user = User.objects.get(email=email)
                user.set_password(password)
                user.save()

                # Clear session after reset
                request.session.flush()

                messages.success(request, "Password reset successful. Please login.")
                return redirect('login')
            except User.DoesNotExist:
                messages.error(request, "User not found.")
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = ResetPasswordForm()
    return render(request, 'reset_password.html', {'form': form})

def property_search(request):
    """Property search with pagination"""
    properties = Property.objects.all().order_by('-created_at')
    form = PropertySearchForm(request.GET or None)
    is_search = False
    
    if form.is_valid():
        is_search = True
        
        # Filter by location
        if form.cleaned_data.get('location'):
            properties = properties.filter(Location__icontains=form.cleaned_data['location'])
        
        # Filter by bank
        if form.cleaned_data.get('bank'):
            properties = properties.filter(Bank=form.cleaned_data['bank'])
        
        # Filter by category
        if form.cleaned_data.get('category'):
            properties = properties.filter(Property_Title=form.cleaned_data['category'])
        
        # Filter by price range
        min_price = form.cleaned_data.get('min_price')
        max_price = form.cleaned_data.get('max_price')
        if min_price:
            properties = properties.filter(Reserve_price__gte=min_price)
        if max_price:
            properties = properties.filter(Reserve_price__lte=max_price)
        
        # Filter by date range
        from_date = form.cleaned_data.get('from_date')
        to_date = form.cleaned_data.get('to_date')
        if from_date:
            properties = properties.filter(Auction_start_date__gte=from_date)
        if to_date:
            properties = properties.filter(Auction_end_date__lte=to_date)
    
    # Pagination - 12 properties per page
    paginator = Paginator(properties, 12)
    page_number = request.GET.get('page')
    
    try:
        page_obj = paginator.page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)
    
    context = {
        'form': form,
        'properties': page_obj,
        'is_search': is_search,
        'total_results': paginator.count,
    }
    
    return render(request, 'properties/property_search.html', context)

def property_list(request):
    return redirect('advanced_search')
