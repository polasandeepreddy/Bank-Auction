from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import UserCreationForm
from reportlab.pdfgen import canvas
from django.urls import reverse
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q
from django.core.mail import send_mail
from django.http import HttpResponse
from reportlab.lib.pagesizes import letter
from reportlab.platypus import *
from reportlab.lib import colors
from reportlab.lib.styles import *
from django.views.decorators.csrf import csrf_exempt
import os
import time
import random
import json
from django.core.mail import send_mail, BadHeaderError
import logging
from django.conf import settings
from .models import *
from .forms import *
import pandas as pd
from io import BytesIO
from django.http import JsonResponse
from django.utils.timezone import make_naive
from django.contrib import messages
from django.contrib.auth.models import User

def is_admin(user):
    return user.is_staff

def home(request):
    """Homepage with paginated properties - 18 per page"""
    # Get all properties ordered by creation date (newest first)
    properties_list = Property.objects.all().order_by('-created_at')
    
    # Paginate with 18 items per page
    paginator = Paginator(properties_list, 18)
    
    # Get page number from GET request
    page = request.GET.get('page')
    
    try:
        properties = paginator.page(page)
    except PageNotAnInteger:
        # If page is not an integer, show first page
        properties = paginator.page(1)
    except EmptyPage:
        # If page is out of range, show last page
        properties = paginator.page(paginator.num_pages)

    # region agent log
    try:
        log_entry = {
            "sessionId": "9f1cbb",
            "runId": "home_initial",
            "hypothesisId": "H1_H2_H3",
            "location": "propertyapp/views.py:34",
            "message": "Home page properties diagnostics",
            "data": {
                "page_number": getattr(properties, "number", None),
                "per_page": getattr(properties.paginator, "per_page", None),
                "total_count": getattr(properties.paginator, "count", None),
                "null_bank_count": sum(1 for p in properties if getattr(p, "Bank_id", None) is None),
                "null_property_title_count": sum(1 for p in properties if getattr(p, "Property_Title_id", None) is None),
            },
            "timestamp": int(time.time() * 1000),
        }
        with open("debug-9f1cbb.log", "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry) + "\n")
    except Exception:
        pass
    # endregion

    context = {
        'properties': properties,
    }
    return render(request, 'properties/home.html', context)

@login_required
def property_detail(request, pk):
    property = get_object_or_404(Property, pk=pk)
    return render(request, 'properties/property_detail.html', {'property': property})

def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)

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
    if request.method == 'GET':
        property_id = request.GET.get('t1', None)
        if property_id:
            try:
                property = Property.objects.get(pk=property_id)
                property.delete()
                return render(request, 'properties/delete_property.html', {'message': 'Property deleted successfully!'})
            except Property.DoesNotExist:
                return render(request, 'properties/delete_property.html', {'message': 'Property not found.'})
    return render(request, 'properties/delete_property.html', {'message': ''})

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
    query = request.GET.get('query', '')
    category = request.GET.get('category', '')

    if category == "gold":
        properties = GoldAuction.objects.filter(
            Q(appl_apac__icontains=query) |
            Q(item__item_title__icontains=query) |
            Q(state__icontains=query) |
            Q(sub_location__icontains=query) |
            Q(branch_name__icontains=query)
        ).order_by('-created_at')
    else:
        properties = Property.objects.filter(
            Q(Title__icontains=query) |
            Q(Location__icontains=query) |
            Q(City__icontains=query) |
            Q(State__icontains=query)
        ).order_by('-created_at')

    return render(request, 'properties/search_property.html', {'properties': properties, 'query': query})

def advanced_search(request):
    form = AdvancedSearchForm(request.GET or None)
    category = request.GET.get('category', '')
    is_search = bool(request.GET)  # Check if it's a search

    if category == "gold":
        properties = GoldAuction.objects.all().order_by('-auction_date')
    else:
        properties = Property.objects.all().order_by('-Auction_start_date')

    if form.is_valid():
        location = form.cleaned_data.get('location')
        bank = form.cleaned_data.get('bank')
        category_form = form.cleaned_data.get('category')
        from_date = form.cleaned_data.get('from_date')
        to_date = form.cleaned_data.get('to_date')
        min_price = form.cleaned_data.get('min_price')
        max_price = form.cleaned_data.get('max_price')

        if category == "gold":
            if location:
                properties = properties.filter(
                    Q(state__icontains=location) |
                    Q(sub_location__icontains=location) |
                    Q(branch_name__icontains=location)
                )
            if from_date:
                properties = properties.filter(auction_date__gte=from_date)
            if to_date:
                properties = properties.filter(auction_date__lte=to_date)
        else:
            if location:
                properties = properties.filter(
                    Q(Location__icontains=location) |
                    Q(City__icontains=location) |
                    Q(State__icontains=location)
                )
            if bank:
                properties = properties.filter(Bank=bank)
            if category_form:
                properties = properties.filter(Property_Title=category_form)
            if from_date:
                properties = properties.filter(Auction_start_date__gte=from_date)
            if to_date:
                properties = properties.filter(Auction_end_date__lte=to_date)
            if min_price:
                properties = properties.filter(Amount__gte=min_price)
            if max_price:
                properties = properties.filter(Amount__lte=max_price)

    paginator = Paginator(properties, 9)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'form': form,
        'properties': page_obj,
        'total_results': properties.count(),
        'is_search': is_search  # Send to template
    }

    return render(request, 'properties/advanced_search.html', context)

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
                    ['jayaramaassociates.info@gmail.com'],  # Your recipient email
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

    description_paragraph = Paragraph(property.Description or "N/A", styles["Normal"])

    data = [
        ['Field', 'Details'],
        ['Auction ID', property.Auction_id],
        ['Title', property.Title],
        ['Location', f"{property.Location}, {property.City}, {property.State}"],
        ['Reserve Price', f"Rs. {indian_currency_format(property.Reserve_price)}"],
        ['EMD Amount', f"Rs. {indian_currency_format(property.EMD_amount)}"],
        ['Bid Increment', f"Rs. {indian_currency_format(property.Bid_increment)}"],
        ['Auction Start Date', entered_auction_start],
        ['Auction End Date', entered_auction_end],
        ['Description', description_paragraph],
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

    with pd.ExcelWriter(response, engine='xlsxwriter') as writer:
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
    properties = GoldAuction.objects.all()
    return render(request, 'properties/home_GoldAuction.html', {'properties': properties})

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

def forgot_password(request):
    if request.method == 'POST':
        form = ForgotPasswordForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            try:
                user = User.objects.get(email=email)
                otp = str(random.randint(100000, 999999))
                request.session['reset_email'] = email
                request.session['reset_otp'] = otp
                request.session['otp_timestamp'] = time.time()

                send_mail(
                    'Your OTP for Password Reset',
                    f'Your OTP is {otp}',
                    'jayaramaassociates.info@gmail.com',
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

@csrf_exempt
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

        if entered_otp == session_otp and email:
            request.session['reset_user_email'] = email
            return redirect('reset_password')  # Make sure this URL exists
        else:
            messages.error(request, "Invalid OTP.")
    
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

from django.shortcuts import render
from .models import Property   # ✅ make sure model name matches your model

def property_list(request):
    properties = Property.objects.all().order_by("-id")
    return render(request, "properties/home.html", {"properties": properties})
