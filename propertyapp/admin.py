import json
import csv

from django import forms
from django.conf import settings
from django.contrib import admin
from django.db.models import Count
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.http import urlencode
from django.utils.translation import gettext_lazy as _

from . import listing_cache
from .models import Bank, Category, GoldAuction, Items, Property
from .templatetags.admin_dashboard import MISSING_DETAILS, missing_fields
from .templatetags.custom_filters import indian_currency, indian_currency_full

# Customize the Django admin site
admin.site.site_header = _("Bank Auctions")
admin.site.site_title = _("Bank Auctions Admin")
admin.site.index_title = _("Home")


def csv_download(filename, header, rows):
    """A CSV file that opens in Excel. Cells that look like formulas are neutralised."""
    def safe(value):
        text = '' if value is None else str(value)
        return "'" + text if text.startswith(('=', '+', '-', '@', '\t', '\r')) else text

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    response.write('﻿')
    writer = csv.writer(response)
    writer.writerow(header)
    writer.writerows([safe(cell) for cell in row] for row in rows)
    return response


def local(moment):
    return timezone.localtime(moment).strftime('%d-%m-%Y %H:%M') if moment else ''


def count_link(total, model, param, pk):
    url = reverse(f'admin:propertyapp_{model}_changelist') + '?' + urlencode({param: pk})
    return format_html('<a href="{}">{}</a>', url, total)


class CountedAdmin(admin.ModelAdmin):
    """Small lookup tables that show how many records use each entry."""
    counted = ''
    list_per_page = 30

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(total=Count(self.counted))


class BankForm(forms.ModelForm):
    class Meta:
        model = Bank
        fields = ['Name', 'Branch', 'IFSC']
        labels = {'Name': 'Bank name', 'IFSC': 'IFSC code'}
        help_texts = {'IFSC': '11 characters, for example SBIN0001234.'}

    def clean_IFSC(self):
        return self.cleaned_data['IFSC'].strip().upper()


@admin.register(Bank)
class BankAdmin(CountedAdmin):
    form = BankForm
    counted = 'properties'
    list_display = ['bank_name', 'Branch', 'IFSC', 'property_count']
    search_fields = ['Name', 'Branch', 'IFSC']
    ordering = ['Name', 'Branch']

    @admin.display(description='Bank name', ordering='Name')
    def bank_name(self, obj):
        return obj.Name

    @admin.display(description='Properties', ordering='total')
    def property_count(self, obj):
        return count_link(obj.total, 'property', 'Bank__id__exact', obj.pk)


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['Property_Title']
        labels = {'Property_Title': 'Property type'}
        help_texts = {'Property_Title': 'For example Residential Flat, Commercial Shop or Agricultural Land.'}


@admin.register(Category)
class CategoryAdmin(CountedAdmin):
    form = CategoryForm
    counted = 'properties'
    list_display = ['type_name', 'property_count']
    search_fields = ['Property_Title']
    ordering = ['Property_Title']

    @admin.display(description='Property type', ordering='Property_Title')
    def type_name(self, obj):
        return obj.Property_Title

    @admin.display(description='Properties', ordering='total')
    def property_count(self, obj):
        return count_link(obj.total, 'property', 'Property_Title__id__exact', obj.pk)


class AuctionStatusFilter(admin.SimpleListFilter):
    title = 'auction status'
    parameter_name = 'auction'

    def lookups(self, request, model_admin):
        return [('live', 'Live now'), ('upcoming', 'Upcoming'), ('closed', 'Closed')]

    def queryset(self, request, queryset):
        now = timezone.now()
        if self.value() == 'live':
            return queryset.filter(Auction_start_date__lte=now, Auction_end_date__gte=now)
        if self.value() == 'upcoming':
            return queryset.filter(Auction_start_date__gt=now)
        if self.value() == 'closed':
            return queryset.filter(Auction_end_date__lt=now)
        return queryset


class MissingDetailsFilter(admin.SimpleListFilter):
    title = 'listing quality'
    parameter_name = 'details'

    def lookups(self, request, model_admin):
        return [('missing', 'Missing details'), ('complete', 'Complete')]

    def queryset(self, request, queryset):
        if self.value() == 'missing':
            return queryset.filter(MISSING_DETAILS)
        if self.value() == 'complete':
            return queryset.exclude(MISSING_DETAILS)
        return queryset


class PropertyTypeFilter(admin.RelatedFieldListFilter):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.title = 'property type'


MONEY_FIELDS = ('Amount','Reserve_price', 'EMD_amount', 'Bid_increment')


class PropertyForm(forms.ModelForm):
    class Meta:
        model = Property
        fields = '__all__'
        labels = {
            'Title': 'Listing title',
            'Property_Title': 'Property type',
            'Location': 'Locality',
            'Pin_code': 'PIN code',
            'Carpet_area': 'Carpet area',
            'Built_up_area': 'Built up area',
            'Project_name': 'Project name',
            'Furnished_status': 'Furnished status',
            'Possession_type': 'Possession type',
            'Action_type': 'Type of action',
            'Loan_available': 'Loan available',
            'Amount': 'Amount (₹)',
            'Reserve_price': 'Reserve price (₹)',
            'EMD_amount': 'EMD amount (₹)',
            'Bid_increment': 'Bid increment (₹)',
            'EMD_submission_date': 'Last date to submit EMD',
            'Auction_start_date': 'Auction starts',
            'Auction_end_date': 'Auction ends',
            'Inspection_start': 'Inspection from',
            'Inspection_end': 'Inspection until',
            'Image': 'Main photo',
            'thumbnail': 'Card photo (optional)',
        }
        help_texts = {
            'Title': 'What buyers see first, for example "1000 sq feet flat for sale in Kukatpally, Hyderabad".',
            'Location': 'Area or street, up to 30 characters.',
            'Reserve_price': 'The lowest price the bank will accept.',
            'thumbnail': 'Shown on listing cards instead of the main photo.',
        }
        widgets = {'Description': forms.Textarea(attrs={'rows': 5, 'class': 'vLargeTextField'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in MONEY_FIELDS:
            if name in self.fields:
                self.fields[name].widget.attrs.update({'data-money': '1', 'min': '0'})
        # The step-by-step form (admin.js) checks these before moving on.
        for field in self.fields.values():
            if field.required:
                # Bank and property type are wrapped in an "add another" widget.
                getattr(field.widget, 'widget', field.widget).attrs['data-required'] = '1'
        # Offer values already used, so the same city is not typed two different ways.
        for name in ('City', 'State', 'Action_type'):
            if name in self.fields:
                used = Property.objects.order_by(name).values_list(name, flat=True).distinct()
                self.fields[name].widget.attrs['data-suggest'] = json.dumps([v for v in used if v])

    def clean(self):
        data = super().clean()

        def wrong_order(first, second, message):
            if data.get(first) and data.get(second) and data[second] < data[first] and second in self.fields:
                self.add_error(second, message)

        wrong_order('Auction_start_date', 'Auction_end_date', 'The auction cannot end before it starts.')
        wrong_order('Inspection_start', 'Inspection_end', 'Inspection cannot end before it starts.')
        for name in MONEY_FIELDS:
            if data.get(name) is not None and data[name] < 0 and name in self.fields:
                self.add_error(name, 'Enter an amount of zero or more.')
        return data


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    form = PropertyForm
    list_display = ['listing', 'bank_name', 'price', 'auction_dates', 'auction_status', 'completeness']
    list_display_links = ['listing']
    list_filter = [AuctionStatusFilter, MissingDetailsFilter, ('Property_Title', PropertyTypeFilter), 'Bank',
                   'State', 'City', 'Possession_type', 'Loan_available']
    search_fields = ['Title', 'Auction_id', 'Location', 'City', 'State', 'Pin_code', 'Bank__Name']
    search_help_text = 'Search by property ID, title, place, PIN code or bank.'
    ordering = ['-created_at']
    list_per_page = 20
    list_select_related = ['Bank', 'Property_Title']
    autocomplete_fields = ['Bank', 'Property_Title']
    readonly_fields = ['property_id', 'created_at', 'image_preview', 'thumbnail_preview']
    save_on_top = True
    empty_value_display = '—'
    actions = ['duplicate', 'offer_loan', 'remove_loan', 'download_csv']

    fieldsets = (
        ('Step 1: What is being sold', {
            'classes': ('wizard-step',),
            'fields': ('property_id', 'Title', ('Bank', 'Property_Title'), 'Description'),
            'description': 'Use the + button beside Bank or Property type to add one that is not listed.',
        }),
        ('Step 2: Where it is', {
            'classes': ('wizard-step',),
            'fields': (('Location', 'City'), ('State', 'Pin_code')),
        }),
        ('Step 3: Price and deposit', {
            'classes': ('wizard-step',),
            'fields': (('Reserve_price', 'Amount'), ('EMD_amount', 'Bid_increment')),
        }),
        ('Step 4: Important dates (India time)', {
            'classes': ('wizard-step',),
            'fields': ('EMD_submission_date', 'Auction_start_date', 'Auction_end_date',
                       'Inspection_start', 'Inspection_end'),
        }),
        ('Step 5: Property particulars', {
            'classes': ('wizard-step',),
            'fields': (('Carpet_area', 'Built_up_area'), 'Project_name',
                       ('Furnished_status', 'Possession_type'), ('Action_type', 'Loan_available')),
            'description': 'Optional, but anything left empty shows as "NA" on the website.',
        }),
        ('Step 6: Photos', {
            'classes': ('wizard-step',),
            'fields': (('Image', 'image_preview'), ('thumbnail', 'thumbnail_preview')),
        }),
        ('Record', {'fields': ('created_at',), 'classes': ('collapse', 'wizard-extra')}),
    )

    # Form helpers
    @admin.display(description='Property ID')
    def property_id(self, obj):
        return obj.Auction_id or 'Created automatically when you save'

    def _photo(self, field):
        if field:
            return format_html('<img src="{}" class="current-photo" alt="Current photo">', field.url)
        return 'No photo yet'

    @admin.display(description='Current main photo')
    def image_preview(self, obj):
        return self._photo(obj.Image)

    @admin.display(description='Current card photo')
    def thumbnail_preview(self, obj):
        return self._photo(obj.thumbnail)

    # List columns
    @admin.display(description='Property', ordering='Title')
    def listing(self, obj):
        photo = (format_html('<img src="{}" alt="">', obj.card_image) if obj.card_image
                 else format_html('<span class="no-photo">No photo</span>'))
        return format_html('<span class="listing-cell">{}<span>{}<small>ID {} · {}, {}</small></span></span>',
                           photo, obj.Title, obj.Auction_id, obj.City, obj.State)

    @admin.display(description='Bank', ordering='Bank__Name')
    def bank_name(self, obj):
        return obj.Bank.Name

    @admin.display(description='Reserve price', ordering='Reserve_price')
    def price(self, obj):
        return format_html('<span class="nowrap" title="{}">{}</span>',
                           indian_currency_full(obj.Reserve_price), indian_currency(obj.Reserve_price))

    @admin.display(description='Auction', ordering='Auction_start_date')
    def auction_dates(self, obj):
        start = timezone.localtime(obj.Auction_start_date)
        return format_html('<span class="nowrap">{}</span><br><small class="nowrap">{}</small>',
                           start.strftime('%d %b %Y'), start.strftime('%I:%M %p'))

    @admin.display(description='Status')
    def auction_status(self, obj):
        labels = {'live': 'Live', 'upcoming': 'Upcoming', 'closed': 'Closed'}
        return format_html('<span class="tag {}">{}</span>', obj.status, labels[obj.status])

    @admin.display(description='Details')
    def completeness(self, obj):
        missing = missing_fields(obj)
        if not missing:
            return format_html('<span class="tag ok">{}</span>', 'Complete')
        return format_html('<span class="tag warn" title="Missing: {}">{} missing</span>',
                           ', '.join(missing), len(missing))

    # Bulk actions
    @admin.action(description='Make a copy of the selected properties', permissions=['add'])
    def duplicate(self, request, queryset):
        total = 0
        for item in queryset:
            item.pk = None
            item._state.adding = True
            item.Auction_id = ''
            item.Title = f'{item.Title[:193]} (copy)'
            item.save()
            self.log_addition(request, item, 'Created as a copy.')
            total += 1
        self.message_user(request, f'{total} copied. Each copy is already visible on the website, '
                                   'so open it and update its details and dates.', 'warning')

    def _set_loan(self, request, queryset, available):
        total = queryset.update(Loan_available=available)
        listing_cache.forget()  # a bulk update sends no save signal
        self.message_user(request, f'{total} updated.')

    @admin.action(description='Mark as "Loan available"', permissions=['change'])
    def offer_loan(self, request, queryset):
        self._set_loan(request, queryset, True)

    @admin.action(description='Remove "Loan available"', permissions=['change'])
    def remove_loan(self, request, queryset):
        self._set_loan(request, queryset, False)

    @admin.action(description='Download as Excel-ready CSV', permissions=['view'])
    def download_csv(self, request, queryset):
        header = ['Property ID', 'Title', 'Bank', 'Type', 'Locality', 'City', 'State', 'PIN code',
                  'Reserve price', 'EMD amount', 'EMD last date', 'Auction start', 'Auction end', 'Status']
        rows = ([p.Auction_id, p.Title, p.Bank.Name, p.Property_Title.Property_Title, p.Location, p.City,
                 p.State, p.Pin_code, p.Reserve_price, p.EMD_amount, local(p.EMD_submission_date),
                 local(p.Auction_start_date), local(p.Auction_end_date), p.status]
                for p in queryset.select_related('Bank', 'Property_Title'))
        return csv_download('properties.csv', header, rows)


class ItemForm(forms.ModelForm):
    class Meta:
        model = Items
        fields = ['item_title']
        labels = {'item_title': 'Item name'}


class GoldSwitch:
    """Removes a gold auction section from the admin while SHOW_GOLD_AUCTION is off."""

    def has_module_permission(self, request):
        return settings.SHOW_GOLD_AUCTION and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return settings.SHOW_GOLD_AUCTION and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return settings.SHOW_GOLD_AUCTION and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return settings.SHOW_GOLD_AUCTION and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return settings.SHOW_GOLD_AUCTION and super().has_delete_permission(request, obj)


@admin.register(Items)
class ItemAdmin(GoldSwitch, CountedAdmin):
    form = ItemForm
    counted = 'gold_auctions'
    list_display = ['item_name', 'auction_count']
    search_fields = ['item_title']
    ordering = ['item_title']

    @admin.display(description='Item', ordering='item_title')
    def item_name(self, obj):
        return obj.item_title

    @admin.display(description='Gold auctions', ordering='total')
    def auction_count(self, obj):
        return count_link(obj.total, 'goldauction', 'item__id__exact', obj.pk)


class GoldDateFilter(admin.SimpleListFilter):
    title = 'auction'
    parameter_name = 'when'

    def lookups(self, request, model_admin):
        return [('upcoming', 'Today or later'), ('past', 'Past')]

    def queryset(self, request, queryset):
        today = timezone.localdate()
        if self.value() == 'upcoming':
            return queryset.filter(auction_date__gte=today)
        if self.value() == 'past':
            return queryset.filter(auction_date__lt=today)
        return queryset


class GoldAuctionForm(forms.ModelForm):
    class Meta:
        model = GoldAuction
        fields = '__all__'
        labels = {
            'appl_apac': 'Application / APAC number',
            'party_name': 'Party name',
            'gross_wgt': 'Gross weight (grams)',
            'sub_location': 'Area',
            'branch_name': 'Branch',
            'auction_date': 'Auction date',
        }


@admin.register(GoldAuction)
class GoldAuctionAdmin(GoldSwitch, admin.ModelAdmin):
    form = GoldAuctionForm
    list_display = ['application', 'party_name', 'item', 'weight', 'branch', 'auction_date']
    list_filter = [GoldDateFilter, 'state', 'branch_name', 'item']
    search_fields = ['appl_apac', 'party_name', 'state', 'sub_location', 'branch_name', 'item__item_title']
    search_help_text = 'Search by application number, party, item or place.'
    date_hierarchy = 'auction_date'
    list_select_related = ['item']
    autocomplete_fields = ['item']
    readonly_fields = ['created_at']
    list_per_page = 20
    save_on_top = True
    empty_value_display = '—'
    actions = ['download_csv']
    fieldsets = (
        ('Step 1: Application and item', {'fields': (('appl_apac', 'party_name'), ('item', 'gross_wgt'))}),
        ('Step 2: Branch', {'fields': (('state', 'sub_location'), 'branch_name')}),
        ('Step 3: Auction date', {'fields': ('auction_date',)}),
        ('Record', {'fields': ('created_at',), 'classes': ('collapse',)}),
    )

    @admin.display(description='Application no.', ordering='appl_apac')
    def application(self, obj):
        return obj.appl_apac

    @admin.display(description='Weight', ordering='gross_wgt')
    def weight(self, obj):
        return f'{obj.gross_wgt:g} g'

    @admin.display(description='Branch', ordering='branch_name')
    def branch(self, obj):
        return format_html('{}<br><small>{}, {}</small>', obj.branch_name, obj.sub_location, obj.state)

    @admin.action(description='Download as Excel-ready CSV', permissions=['view'])
    def download_csv(self, request, queryset):
        header = ['Application no.', 'Party name', 'Item', 'Gross weight (g)', 'State', 'Area', 'Branch', 'Auction date']
        rows = ([g.appl_apac, g.party_name, g.item.item_title, g.gross_wgt, g.state, g.sub_location,
                 g.branch_name, g.auction_date.strftime('%d-%m-%Y')]
                for g in queryset.select_related('item'))
        return csv_download('gold_auctions.csv', header, rows)
