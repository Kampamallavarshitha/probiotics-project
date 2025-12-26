"""
Utility functions for the company scraper.
Handles URL normalization, validation, and common patterns.
"""

import re
from urllib.parse import urljoin, urlparse
from datetime import datetime, timezone


def normalize_url(url: str) -> str:
    """Ensure URL has proper scheme."""
    if not url:
        return ""
    url = url.strip()
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    return url.rstrip('/')


def is_valid_internal_url(url: str, base_domain: str) -> bool:
    """Check if URL belongs to the same domain."""
    try:
        parsed = urlparse(url)
        return base_domain in parsed.netloc
    except:
        return False


def extract_domain(url: str) -> str:
    """Extract domain from URL."""
    try:
        parsed = urlparse(normalize_url(url))
        return parsed.netloc.replace('www.', '')
    except:
        return ""


def get_timestamp() -> str:
    """Get current UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def clean_text(text: str) -> str:
    """Clean and normalize extracted text."""
    if not text:
        return ""
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def extract_emails(text: str) -> list:
    """Extract email addresses from text."""
    pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    emails = re.findall(pattern, text)
    # Filter out common false positives
    filtered = [e for e in emails if not e.endswith(('.png', '.jpg', '.gif'))]
    return list(set(filtered))


def extract_phones(text: str) -> list:
    """Extract phone numbers from text."""
    patterns = [
        r'\+?1?[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',
        r'\+\d{1,3}[-.\s]?\d{2,5}[-.\s]?\d{3,10}',
        r'\d{3,5}[-.\s]?\d{3,10}'
    ]
    phones = []
    for pattern in patterns:
        found = re.findall(pattern, text)
        phones.extend(found)
    # Clean and deduplicate
    cleaned = [re.sub(r'[^\d+]', '', p) for p in phones]
    return list(set([p for p in cleaned if len(p) >= 10]))


def find_social_links(soup, base_url: str) -> dict:
    """Extract social media links from page."""
    social_patterns = {
        'linkedin': r'linkedin\.com',
        'twitter': r'(twitter\.com|x\.com)',
        'facebook': r'facebook\.com',
        'instagram': r'instagram\.com',
        'youtube': r'youtube\.com',
        'github': r'github\.com'
    }
    
    found = {}
    for link in soup.find_all('a', href=True):
        href = link['href']
        for platform, pattern in social_patterns.items():
            if re.search(pattern, href, re.I) and platform not in found:
                found[platform] = href
    
    return found


# Priority pages for crawling
PRIORITY_PAGES = [
    '/about', '/about-us', '/company', '/who-we-are',
    '/products', '/services', '/solutions', '/offerings',
    '/industries', '/sectors', '/markets',
    '/contact', '/contact-us', '/get-in-touch',
    '/careers', '/jobs', '/join-us', '/work-with-us',
    '/pricing', '/plans',
    '/customers', '/clients', '/case-studies', '/testimonials',
    '/team', '/leadership', '/management'
]
