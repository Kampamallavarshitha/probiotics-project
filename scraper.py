"""
Company Profile Scraper - Single File Version
Run: python scraper.py https://example.com
"""

import requests
from bs4 import BeautifulSoup
import re
import json
import sys
import time
from urllib.parse import urljoin, urlparse
from datetime import datetime, timezone


# ============== UTILITY FUNCTIONS ==============

def normalize_url(url):
    """Ensure URL has proper scheme."""
    if not url:
        return ""
    url = url.strip()
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    return url.rstrip('/')


def extract_domain(url):
    """Extract domain from URL."""
    try:
        parsed = urlparse(normalize_url(url))
        return parsed.netloc.replace('www.', '')
    except:
        return ""


def clean_text(text):
    """Clean and normalize extracted text."""
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def is_valid_internal_url(url, base_domain):
    """Check if URL belongs to the same domain."""
    try:
        parsed = urlparse(url)
        return base_domain in parsed.netloc
    except:
        return False


def extract_emails(text):
    """Extract email addresses from text."""
    pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    emails = re.findall(pattern, text)
    filtered = [e for e in emails if not e.endswith(('.png', '.jpg', '.gif'))]
    return list(set(filtered))


def extract_phones(text):
    """Extract phone numbers from text."""
    patterns = [
        r'\+?1?[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',
        r'\+\d{1,3}[-.\s]?\d{2,5}[-.\s]?\d{3,10}',
    ]
    phones = []
    for pattern in patterns:
        found = re.findall(pattern, text)
        phones.extend(found)
    cleaned = [re.sub(r'[^\d+]', '', p) for p in phones]
    return list(set([p for p in cleaned if len(p) >= 10]))


# Priority pages to crawl
PRIORITY_PATHS = [
    '/about', '/about-us', '/company',
    '/products', '/services', '/solutions',
    '/contact', '/contact-us',
    '/careers', '/jobs',
    '/pricing',
]


# ============== MAIN SCRAPER CLASS ==============

class CompanyScraper:
    """Scrapes company information from a website."""
    
    def __init__(self, url):
        self.base_url = normalize_url(url)
        self.domain = extract_domain(self.base_url)
        self.visited = set()
        self.errors = []
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
    
    def fetch_page(self, url):
        """Fetch HTML from URL."""
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            if 'text/html' in response.headers.get('content-type', ''):
                return response.text
        except requests.exceptions.Timeout:
            self.errors.append(f"Timeout: {url}")
        except requests.exceptions.RequestException as e:
            self.errors.append(f"Error fetching {url}: {str(e)[:50]}")
        return None
    
    def parse_page(self, html, url):
        """Parse HTML and extract data."""
        soup = BeautifulSoup(html, 'html.parser')
        
        # Remove script/style elements
        for tag in soup(['script', 'style', 'nav', 'footer']):
            tag.decompose()
        
        text_content = clean_text(soup.get_text())
        
        # Extract title
        title = ""
        title_tag = soup.find('title')
        if title_tag:
            title = clean_text(title_tag.get_text())
        
        # Extract meta description
        meta_desc = ""
        meta = soup.find('meta', attrs={'name': 'description'})
        if meta and meta.get('content'):
            meta_desc = clean_text(meta['content'])
        
        # Extract links
        links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            if href and not href.startswith(('#', 'javascript:', 'mailto:', 'tel:')):
                full_url = urljoin(url, href)
                if is_valid_internal_url(full_url, self.domain):
                    links.append(full_url)
        
        # Extract social links
        social = {}
        social_patterns = {
            'linkedin': r'linkedin\.com',
            'twitter': r'(twitter\.com|x\.com)',
            'facebook': r'facebook\.com',
            'instagram': r'instagram\.com',
            'youtube': r'youtube\.com',
        }
        for a in soup.find_all('a', href=True):
            href = a['href']
            for platform, pattern in social_patterns.items():
                if re.search(pattern, href, re.I) and platform not in social:
                    social[platform] = href
        
        # Extract emails and phones
        emails = extract_emails(str(soup))
        phones = extract_phones(text_content)
        
        # Try to find address
        address = ""
        addr_tag = soup.find('address')
        if addr_tag:
            address = clean_text(addr_tag.get_text())
        
        return {
            'title': title,
            'description': meta_desc,
            'text': text_content[:2000],
            'links': list(set(links)),
            'social': social,
            'emails': emails,
            'phones': phones,
            'address': address
        }
    
    def detect_key_pages(self, all_urls):
        """Identify which key pages were found."""
        key_pages = {}
        patterns = {
            'about': ['/about', '/company', '/who-we-are'],
            'products': ['/products', '/services', '/solutions'],
            'pricing': ['/pricing', '/plans'],
            'careers': ['/careers', '/jobs'],
            'contact': ['/contact'],
        }
        
        for page_type, paths in patterns.items():
            for url in all_urls:
                if any(path in url.lower() for path in paths):
                    key_pages[page_type] = url
                    break
        
        return key_pages
    
    def detect_signals(self, all_text):
        """Detect business signals from text."""
        text_lower = all_text.lower()
        signals = {}
        
        if any(w in text_lower for w in ['our clients', 'trusted by', 'customers include']):
            signals['has_clients'] = True
        if any(w in text_lower for w in ['testimonial', 'reviews', 'what our customers']):
            signals['has_testimonials'] = True
        if any(w in text_lower for w in ['case study', 'success story']):
            signals['has_case_studies'] = True
        if any(w in text_lower for w in ['certified', 'iso', 'certification']):
            signals['has_certifications'] = True
        if any(w in text_lower for w in ['award', 'recognized', 'featured in']):
            signals['has_awards'] = True
        
        return signals
    
    def scrape(self):
        """Main scraping method."""
        print(f"\n{'='*60}")
        print(f"🔍 Scraping: {self.base_url}")
        print(f"{'='*60}\n")
        
        start_time = time.time()
        all_data = []
        
        # Fetch homepage
        print("📄 Fetching homepage...")
        homepage_html = self.fetch_page(self.base_url)
        
        if not homepage_html:
            return {
                'success': False,
                'error': 'Could not fetch homepage',
                'url': self.base_url
            }
        
        self.visited.add(self.base_url)
        homepage_data = self.parse_page(homepage_html, self.base_url)
        all_data.append(homepage_data)
        
        # Build list of pages to visit
        pages_to_visit = []
        
        # Add priority pages
        for path in PRIORITY_PATHS:
            full_url = urljoin(self.base_url, path)
            if full_url not in self.visited:
                pages_to_visit.append(full_url)
        
        # Add discovered links from homepage
        for link in homepage_data['links'][:20]:
            if link not in self.visited and link not in pages_to_visit:
                pages_to_visit.append(link)
        
        # Crawl additional pages (max 10)
        for url in pages_to_visit[:10]:
            if url in self.visited:
                continue
            
            print(f"📄 Fetching: {url}")
            time.sleep(0.3)  # Be polite
            
            html = self.fetch_page(url)
            if html:
                self.visited.add(url)
                data = self.parse_page(html, url)
                all_data.append(data)
        
        # Aggregate all data
        all_emails = set()
        all_phones = set()
        all_social = {}
        all_text = ""
        address = ""
        
        for data in all_data:
            all_emails.update(data['emails'])
            all_phones.update(data['phones'])
            all_social.update(data['social'])
            all_text += " " + data['text']
            if not address and data['address']:
                address = data['address']
        
        # Get company name from homepage title
        company_name = homepage_data['title'].split('|')[0].split('-')[0].strip()
        if not company_name:
            company_name = self.domain
        
        # Build final profile
        key_pages = self.detect_key_pages(self.visited)
        signals = self.detect_signals(all_text)
        
        profile = {
            'success': True,
            'identity': {
                'company_name': company_name,
                'website_url': self.base_url,
                'tagline': homepage_data['description'][:200] if homepage_data['description'] else 'NOT_FOUND'
            },
            'business_summary': {
                'description': homepage_data['description'] or 'NOT_FOUND',
                'target_segments': 'REQUIRES_MANUAL_REVIEW'
            },
            'evidence': {
                'key_pages_detected': key_pages if key_pages else {'status': 'NOT_FOUND'},
                'signals_found': signals if signals else {'status': 'NONE_DETECTED'},
                'social_links': all_social if all_social else {'status': 'NOT_FOUND'}
            },
            'contact': {
                'emails': list(all_emails) if all_emails else ['NOT_FOUND'],
                'phones': list(all_phones) if all_phones else ['NOT_FOUND'],
                'address': address or 'NOT_FOUND',
                'contact_page': key_pages.get('contact', 'NOT_FOUND')
            },
            'hiring': {
                'careers_page': key_pages.get('careers', 'NOT_FOUND')
            },
            'metadata': {
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'pages_crawled': list(self.visited),
                'total_pages': len(self.visited),
                'duration_seconds': round(time.time() - start_time, 2),
                'errors': self.errors if self.errors else ['NONE']
            }
        }
        
        return profile


# ============== MAIN EXECUTION ==============

def main():
    if len(sys.argv) < 2:
        print("\n" + "="*50)
        print("🏢 COMPANY PROFILE SCRAPER")
        print("="*50)
        print("\nUsage: python scraper.py <website_url>")
        print("\nExamples:")
        print("  python scraper.py https://freshworks.com")
        print("  python scraper.py https://notion.so")
        print("  python scraper.py https://stripe.com")
        print("="*50 + "\n")
        return
    
    url = sys.argv[1]
    
    # Create scraper and run
    scraper = CompanyScraper(url)
    profile = scraper.scrape()
    
    # Print results
    print("\n" + "="*60)
    print("📋 COMPANY PROFILE")
    print("="*60)
    print(json.dumps(profile, indent=2))
    
    # Save to file
    filename = f"output_{extract_domain(url).replace('.', '_')}.json"
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(profile, f, indent=2)
    
    print(f"\n✅ Saved to: {filename}")


if __name__ == "__main__":
    main()
