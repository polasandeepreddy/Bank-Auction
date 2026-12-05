from django import template
from django.utils.safestring import mark_safe
import re

register = template.Library()

# =====================================================
# INDIAN CURRENCY FORMAT (ABBREVIATED - L/Cr)
# =====================================================

@register.filter(name="indian_currency", is_safe=True)
def indian_currency(amount):
    """
    Convert number into Indian readable format with abbreviations:
    753673 -> ₹ 7.54 L
    56355656 -> ₹ 5.64 Cr
    1250000 -> ₹ 12.50 L
    45000 -> ₹ 45,000
    """

    if amount in (None, ""):
        return ""

    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return amount

    if amount >= 10000000:  # Crore
        value = amount / 10000000
        # Remove .00 if it's a whole number
        if value.is_integer():
            return mark_safe(f"₹ {int(value)} Cr")
        return mark_safe(f"₹ {value:.2f} Cr".rstrip('0').rstrip('.') if '.' in f"{value:.2f}" else f"₹ {value:.2f} Cr")

    elif amount >= 100000:  # Lakh
        value = amount / 100000
        # Remove .00 if it's a whole number
        if value.is_integer():
            return mark_safe(f"₹ {int(value)} L")
        return mark_safe(f"₹ {value:.2f} L".rstrip('0').rstrip('.') if '.' in f"{value:.2f}" else f"₹ {value:.2f} L")

    else:
        # Normal Indian comma formatting for smaller amounts
        amount = int(amount)
        s = str(amount)

        if len(s) > 3:
            last3 = s[-3:]
            rest = s[:-3]

            parts = []
            while len(rest) > 2:
                parts.insert(0, rest[-2:])
                rest = rest[:-2]

            if rest:
                parts.insert(0, rest)

            formatted = ",".join(parts) + "," + last3
        else:
            formatted = s

        return mark_safe(f"₹ {formatted}")


# =====================================================
# INDIAN CURRENCY FORMAT (FULL - NO ABBREVIATIONS)
# =====================================================

@register.filter(name="indian_currency_full", is_safe=True)
def indian_currency_full(amount):
    """
    Format number into Indian currency format without abbreviations
    Example: 1500000 -> ₹ 15,00,000
    Example: 12500000 -> ₹ 1,25,00,000
    Example: 45000 -> ₹ 45,000
    """
    if amount in (None, ""):
        return ""

    try:
        # Convert to integer to remove decimal places
        amount = int(float(amount))
    except (TypeError, ValueError):
        return amount

    # Convert to string for formatting
    integer_part = str(amount)

    if len(integer_part) > 3:
        last_three = integer_part[-3:]
        rest = integer_part[:-3]

        parts = []
        while len(rest) > 2:
            parts.insert(0, rest[-2:])
            rest = rest[:-2]

        if rest:
            parts.insert(0, rest)

        formatted = ",".join(parts) + "," + last_three
    else:
        formatted = integer_part

    return mark_safe(f"₹ {formatted}")


# =====================================================
# BASIC MATH FILTERS
# =====================================================

@register.filter
def subtract(value, arg):
    """Usage: {{ value|subtract:arg }}"""
    try:
        return float(value) - float(arg)
    except (TypeError, ValueError):
        return 0


@register.filter
def multiply(value, arg):
    """Usage: {{ value|multiply:0.1 }}"""
    try:
        return float(value) * float(arg)
    except (TypeError, ValueError):
        return 0


# =====================================================
# AGGREGATION FILTERS
# =====================================================

@register.filter
def sum_reserve_price(properties):
    """Usage: {{ properties|sum_reserve_price }}"""
    total = 0
    if not properties:
        return total
    for prop in properties:
        # Works for both QuerySets and lists of dictionaries
        price = getattr(prop, "Amount", None) or prop.get("Amount") if isinstance(prop, dict) else getattr(prop, "Amount", 0)
        if price:
            try:
                total += float(price)
            except (ValueError, TypeError):
                continue
    return total


@register.filter
def sum_emd(properties):
    """Usage: {{ properties|sum_emd }}"""
    total = 0
    if not properties:
        return total
    for prop in properties:
        emd = getattr(prop, "EMD_amount", None) or prop.get("EMD_amount") if isinstance(prop, dict) else getattr(prop, "EMD_amount", 0)
        if emd:
            try:
                total += float(emd)
            except (ValueError, TypeError):
                continue
    return total


# =====================================================
# URL REPLACE (PAGINATION)
# =====================================================

@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    """
    Replace or add parameters in the current URL
    Usage: {% url_replace page=2 %}
    """
    request = context.get("request")
    if not request:
        return ""

    query = request.GET.copy()
    for key, value in kwargs.items():
        if value is None or value == "":
            if key in query:
                del query[key]
        else:
            query[key] = value

    return query.urlencode()


@register.simple_tag
def page_numbers(page):
    """Page numbers to show, such as 1 … 4 5 6 … 10."""
    return list(page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1))


# =====================================================
# TEXT FORMATTING FILTERS
# =====================================================

@register.filter
def remove_page_param(url):
    """Remove page parameter from URL"""
    if not url:
        return ""
    return re.sub(r'[&?]page=\d+', '', url)


@register.filter
def intcomma(value):
    """Format number with Indian comma separators"""
    try:
        value = int(float(value))
        return f"{value:,}"
    except (ValueError, TypeError):
        return value


@register.filter
def truncatechars(value, arg):
    """Truncate string to specified number of characters"""
    try:
        arg = int(arg)
        if len(value) <= arg:
            return value
        return value[:arg] + "..."
    except (ValueError, TypeError):
        return value


@register.filter
def get_item(dictionary, key):
    """Get item from dictionary by key"""
    return dictionary.get(key)


# =====================================================
# DATE FILTERS (if needed)
# =====================================================

@register.filter
def days_until(date):
    """Calculate days until date"""
    from django.utils import timezone
    if not date:
        return "N/A"
    delta = date - timezone.now().date()
    return delta.days