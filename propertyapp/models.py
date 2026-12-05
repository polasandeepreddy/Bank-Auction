from django.db import models
from django.urls import reverse
from django.core.validators import *
from django.utils import timezone


class PropertyManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().order_by('-created_at')

# Bank Model
class Bank(models.Model):
    Name = models.CharField(max_length=30)
    Branch = models.CharField(max_length=50)
    IFSC = models.CharField(
        max_length=11, 
        validators=[RegexValidator(regex=r'^[A-Z]{4}0[A-Z0-9]{6}$', message='Invalid IFSC code')]
    )

    def __str__(self):
        return self.Name

    class Meta:
        verbose_name_plural = "Banks"

# Category Model
class Category(models.Model):
    Property_Title = models.CharField(max_length=30)

    def __str__(self):
        return self.Property_Title

    class Meta:
        verbose_name_plural = "Categories"

# Property Model
class Property(models.Model):
    Auction_id = models.CharField(max_length=10, unique=True, blank=True)  # Auto-generated the Auction-id 
    Title = models.CharField(max_length=200)
    Bank = models.ForeignKey(Bank, on_delete=models.CASCADE, related_name="properties")
    Property_Title = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="properties")
    Description = models.TextField()
    Location = models.CharField(max_length=30)
    City = models.CharField(max_length=20)
    State = models.CharField(max_length=20)
    Amount = models.DecimalField(max_digits=14, decimal_places=2)
    Reserve_price = models.DecimalField(max_digits=14, decimal_places=2)
    EMD_amount = models.DecimalField(max_digits=12, decimal_places=2)
    Bid_increment = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    EMD_submission_date = models.DateTimeField()
    Auction_start_date = models.DateTimeField()
    Auction_end_date = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)  # Automatically set on creation
    Image = models.ImageField(upload_to='images/', blank=True, null=True, help_text="Main property image")
    thumbnail = models.ImageField(upload_to='thumbnails/', blank=True, null=True, help_text="Thumbnail image for property cards (optional)")

    # Listing particulars (all optional; shown as "NA" until filled in)
    POSSESSION_CHOICES = [('symbolic', 'Symbolic'), ('physical', 'Physical')]
    FURNISHED_CHOICES = [
        ('unfurnished', 'Unfurnished'),
        ('semi', 'Semi-Furnished'),
        ('furnished', 'Furnished'),
    ]
    Pin_code = models.CharField(
        max_length=6, blank=True,
        validators=[RegexValidator(regex=r'^[1-9][0-9]{5}$', message='Enter a 6 digit PIN code')])
    Carpet_area = models.CharField(max_length=40, blank=True, help_text="e.g. 1000 sq feet")
    Built_up_area = models.CharField(max_length=40, blank=True, help_text="e.g. 1058 sq feet")
    Project_name = models.CharField(max_length=200, blank=True)
    Furnished_status = models.CharField(max_length=12, choices=FURNISHED_CHOICES, blank=True)
    Possession_type = models.CharField(max_length=10, choices=POSSESSION_CHOICES, blank=True)
    Action_type = models.CharField(max_length=60, blank=True, help_text="e.g. Under SARFAESI")
    Inspection_start = models.DateTimeField(null=True, blank=True)
    Inspection_end = models.DateTimeField(null=True, blank=True)
    Loan_available = models.BooleanField(default=False)

    objects = PropertyManager()  # Apply ordering

    def save(self, *args, **kwargs):
        if not self.Auction_id:  # Generate only if it's empty
            current_year = timezone.now().year  # Get current year
            used = Property.objects.filter(
                Auction_id__endswith=f"-{current_year}").values_list('Auction_id', flat=True)
            # Highest number so far; IDs typed in another format are ignored.
            numbers = [int(prefix) for prefix in (value.split('-')[0] for value in used) if prefix.isdecimal()]
            self.Auction_id = f"{max(numbers, default=0) + 1}-{current_year}"  # New Auction ID
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.Auction_id} - {self.Title}"

    @property
    def status(self):
        """'upcoming', 'live' or 'closed' based on the auction window."""
        now = timezone.now()
        if now < self.Auction_start_date:
            return 'upcoming'
        if now <= self.Auction_end_date:
            return 'live'
        return 'closed'

    @property
    def card_image(self):
        for field in (self.thumbnail, self.Image):
            if field:
                return field.url
        return ''

    def get_absolute_url(self):
        return reverse('property_detail', args=[str(self.id)])

    class Meta:
        verbose_name_plural = "Properties"
        ordering = ['-created_at']


class Items(models.Model):
    item_title = models.CharField(max_length=255)

    def __str__(self):
        return self.item_title
    
    class Meta:
        verbose_name_plural = "Items"

class GoldAuction(models.Model):
    appl_apac = models.CharField(max_length=100)
    party_name = models.CharField(max_length=255, null=True, blank=True)
    item = models.ForeignKey(Items, on_delete=models.CASCADE, related_name="gold_auctions")
    gross_wgt = models.FloatField(validators=[MinValueValidator(0)])
    state = models.CharField(max_length=100)
    sub_location = models.CharField(max_length=100)
    branch_name = models.CharField(max_length=100)
    auction_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Gold Auctions"

    def __str__(self):
        return f"{self.item.item_title} - {self.auction_date}"

    def get_absolute_url(self):
        return reverse('goldauction_detail', args=[str(self.id)])