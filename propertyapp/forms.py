from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import *
from captcha.fields import CaptchaField
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password


class PropertyForm(forms.ModelForm):
    class Meta:
        model = Property
        fields = ['Auction_id', 'Title', 'Bank', 'Property_Title', 'Description', 'Location', 'City', 'State', 'Amount', 'Reserve_price', 'EMD_amount', 'Bid_increment', 'EMD_submission_date', 'Auction_start_date', 'Auction_end_date', 'Image',
                  'Pin_code', 'Carpet_area', 'Built_up_area', 'Project_name', 'Furnished_status',
                  'Possession_type', 'Action_type', 'Inspection_start', 'Inspection_end', 'Loan_available']
        

class BankForm(forms.ModelForm):
    class Meta:
        model = Bank
        fields = ['Name', 'Branch', 'IFSC']

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['Property_Title']
    
class PropertySearchForm(forms.Form):
    query = forms.CharField(max_length=100, required=False, label="Search")


class AdvancedSearchForm(forms.Form):
    location = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter location',
        })
    )
    
    bank = forms.ModelChoiceField(
        queryset=Bank.objects.all(),
        required=False,
        empty_label="List of bank",
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )
    
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(),
        required=False,
        empty_label="Select a category",
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )
    
    from_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
            'placeholder': 'dd-mm-yyyy'
        })
    )
    
    to_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
            'placeholder': 'dd-mm-yyyy'
        })
    )
    
    min_price = forms.DecimalField(
        required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Min price'
        })
    )
    
    max_price = forms.DecimalField(
        required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Max price'
        })
    )
    
    POSSESSION_CHOICES = [
        ('all', 'All Possession'),
        ('physical', 'Physical'),
        ('symbolic', 'Symbolic')
    ]
    
    possession_type = forms.ChoiceField(
        choices=POSSESSION_CHOICES,
        initial='all',
        required=False,
        widget=forms.RadioSelect(attrs={
            'class': 'form-check-input'
        })
    )

class SignUpForm(forms.ModelForm):
    password1 = forms.CharField(widget=forms.PasswordInput, label="Password")
    password2 = forms.CharField(widget=forms.PasswordInput, label="Confirm Password")
    captcha = CaptchaField()

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Without an email the password could never be reset.
        self.fields['email'].required = True

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError("Email is already in use.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 and password2 and password1 != password2:
            raise ValidationError("Passwords do not match.")

        if password1:
            user = User(username=cleaned_data.get('username', ''), email=cleaned_data.get('email', ''))
            try:
                validate_password(password1, user)
            except ValidationError as error:
                self.add_error('password1', error)

        return cleaned_data


class LoginForm(forms.Form):
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput)

class ContactForm(forms.Form):
    name = forms.CharField(max_length=100)
    email = forms.EmailField()
    message = forms.CharField(widget=forms.Textarea)


class GoldAuctionForm(forms.ModelForm):
    class Meta:
        model = GoldAuction
        fields = ['appl_apac', 'party_name', 'item', 'gross_wgt', 'state', 
                  'sub_location', 'branch_name', 'auction_date']
        widgets = {
            'auction_date': forms.DateInput(attrs={'type': 'date'}),
        }

#ForgotPasswordForm

class ForgotPasswordForm(forms.Form):
    email = forms.EmailField(label='Enter your registered email')

class ResetPasswordForm(forms.Form):
    new_password1 = forms.CharField(widget=forms.PasswordInput, label="New Password")
    new_password2 = forms.CharField(widget=forms.PasswordInput, label="Confirm Password")

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get("new_password1")
        password2 = cleaned_data.get("new_password2")

        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("Passwords do not match.")
        if password1:
            try:
                validate_password(password1)
            except ValidationError as error:
                self.add_error('new_password1', error)
        return cleaned_data
