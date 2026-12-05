from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from django.utils.html import format_html
from .models import *

# Customize the Django admin site
admin.site.site_header = _("Jayarama Associates Administration")
admin.site.site_title = _("Jayarama Admin Portal")
admin.site.index_title = _("Welcome to Admin Panel")

@admin.register(Bank)
class BankAdmin(admin.ModelAdmin):
    list_display = ['Name', 'Branch', 'IFSC']
    search_fields = ['Name', 'Branch', 'IFSC']
    list_per_page = 20

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['Property_Title']
    search_fields = ['Property_Title']
    list_per_page = 20

@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    readonly_fields = ('Auction_id', 'created_at', 'image_preview', 'thumbnail_preview')
    list_display = [
        'Auction_id', 'Title', 'Bank', 'Property_Title', 'City', 
        'Reserve_price', 'thumbnail_preview_small', 'auction_status'
    ]
    list_filter = ['Bank', 'City', 'State', 'Property_Title', 'Auction_start_date', 'Auction_end_date']
    search_fields = ['Title', 'Auction_id', 'Location', 'City', 'State']
    ordering = ['-created_at']
    list_per_page = 20
    list_select_related = ['Bank', 'Property_Title']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('Auction_id', 'Title', 'Description', 'Property_Title')
        }),
        ('Location Details', {
            'fields': ('Location', 'City', 'State')
        }),
        ('Bank Information', {
            'fields': ('Bank',)
        }),
        ('Financial Details', {
            'fields': ('Amount', 'Reserve_price', 'EMD_amount', 'Bid_increment')
        }),
        ('Auction Timeline', {
            'fields': ('EMD_submission_date', 'Auction_start_date', 'Auction_end_date')
        }),
        ('Images', {
            'fields': ('Image', 'image_preview', 'thumbnail', 'thumbnail_preview'),
            'classes': ('wide',)
        }),
        ('Metadata', {
            'fields': ('created_at',)
        }),
    )
    
    def image_preview(self, obj):
        if obj.Image and obj.Image.url:
            return format_html('<img src="{}" width="100" height="100" style="object-fit: cover; border-radius: 5px;" />', obj.Image.url)
        return "No main image uploaded"
    image_preview.short_description = 'Main Image Preview'
    
    def thumbnail_preview(self, obj):
        if obj.thumbnail and obj.thumbnail.url:
            return format_html('<img src="{}" width="100" height="100" style="object-fit: cover; border-radius: 5px;" />', obj.thumbnail.url)
        elif obj.Image and obj.Image.url:
            return format_html('<img src="{}" width="100" height="100" style="object-fit: cover; border-radius: 5px; opacity: 0.7;" />', obj.Image.url)
        return "No thumbnail uploaded"
    thumbnail_preview.short_description = 'Thumbnail Preview'
    
    def thumbnail_preview_small(self, obj):
        if obj.thumbnail and obj.thumbnail.url:
            return format_html('<img src="{}" width="40" height="40" style="object-fit: cover; border-radius: 5px;" />', obj.thumbnail.url)
        elif obj.Image and obj.Image.url:
            return format_html('<img src="{}" width="40" height="40" style="object-fit: cover; border-radius: 5px; opacity: 0.7;" />', obj.Image.url)
        return "No image"
    thumbnail_preview_small.short_description = 'Image'
    
    def auction_status(self, obj):
        now = timezone.now()
        if obj.Auction_start_date <= now and obj.Auction_end_date >= now:
            return format_html('<span style="color: green; font-weight: bold;">● Live</span>')
        elif obj.Auction_start_date > now:
            return format_html('<span style="color: orange; font-weight: bold;">○ Upcoming</span>')
        else:
            return format_html('<span style="color: gray; font-weight: bold;">● Closed</span>')
    auction_status.short_description = 'Status'

@admin.register(Items)
class ItemAdmin(admin.ModelAdmin):
    list_display = ['item_title']
    search_fields = ['item_title']
    list_per_page = 20

@admin.register(GoldAuction)
class GoldAuctionAdmin(admin.ModelAdmin):
    list_display = ('appl_apac', 'party_name', 'item', 'gross_wgt', 'state', 'auction_date')
    search_fields = ('appl_apac', 'state', 'branch_name', 'party_name')
    list_filter = ('state', 'branch_name', 'auction_date')
    list_per_page = 20
    readonly_fields = ('created_at',)