"""
Main extraction logic - crawls website and aggregates data.
"""

import requests
from urllib.parse import urljoin, urlparse
from typing import Dict, List, Optional
import time

from .parser import PageParser
from .utils import (
    normalize_url, is_valid_internal_url, extract_domain,
    get_timestamp, clean_text, PRIORITY_PAGES
)


class CompanyExtractor:
    """
    Extracts structured company information from a website.
    Crawls multiple pages and aggregates findings.
    """
    
    MAX_PAGES = 12
    REQUEST_TIMEOUT = 10
    DELAY_BETWEEN_REQUESTS = 0.5
    
    def __init__(self, url: str):
        self.base_url = normalize_url(url)
        self.domain = extract_domain(self.base_url)
        self.visited_urls = set()
        self.pages_data = []
        self.errors = []
        
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (compatible; CompanyProfileBot/1.0)',
            'Accept': 'text/html,application/xhtml+xml',
            'Accept-Language': 'en-US,en;q=0.9'
        }
    
    def _fetch_page(self, url: str) -> Optional[str]:
        """Fetch HTML content from URL."""
        try:
            response = requests.get(
                url, 
                headers=self.headers, 
                timeout=self.REQUEST_TIMEOUT,
                allow_redirects=True
            )
            response.raise_for_status()
            
            # Check if it's HTML
            content_type = response.headers.get('content-type', '')
            if 'text/html' not in content_type.lower():
                return None
            
            return response.text
            
        except requests.exceptions.Timeout:
            self.errors.append(f"Timeout: {url}")
        except requests.exceptions.HTTPError as e:
            self.errors.append(f"HTTP Error {e.response.status_code}: {url}")
        except requests.exceptions.RequestException as e:
            self.errors.append(f"Request failed: {url} - {str(e)[:50]}")
        
        return None
    
    def _discover_pages(self, homepage_parser: PageParser) -> List[str]:
        """Discover important pages to crawl."""
        discovered = []
        all_links = homepage_parser.get_all_links()
        
        # First, check for priority pages
        for priority_path in PRIORITY_PAGES:
            full_url = urljoin(self.base_url, priority_path)
            if full_url not in self.visited_urls:
                discovered.append(full_url)
        
        # Then add links found on homepage
        for link in all_links:
            href = link['href']
            if not href or href.startswith(('#', 'javascript:', 'mailto:', 'tel:')):
                continue
            
            full_url = urljoin(self.base_url, href)
            
            if (is_valid_internal_url(full_url, self.domain) and 
                full_url not in self.visited_urls and
                full_url not in discovered):
                # Prioritize if link text suggests important page
                text_lower = link['text'].lower()
                if any(word in text_lower for word in 
                       ['about', 'product', 'service', 'contact', 'career', 'team']):
                    discovered.insert(0, full_url)
                else:
                    discovered.append(full_url)
        
        return discovered[:self.MAX_PAGES]
    
    def _detect_key_pages(self) -> Dict[str, str]:
        """Identify which key pages exist."""
        key_pages = {}
        page_patterns = {
            'about': ['/about', '/company', '/who-we-are'],
            'products': ['/products', '/services', '/solutions', '/offerings'],
            'industries': ['/industries', '/sectors', '/markets'],
            'pricing': ['/pricing', '/plans'],
            'careers': ['/careers', '/jobs', '/join'],
            'contact': ['/contact', '/get-in-touch']
        }
        
        for page_type, patterns in page_patterns.items():
            for url in self.visited_urls:
                url_lower = url.lower()
                if any(pattern in url_lower for pattern in patterns):
                    key_pages[page_type] = url
                    break
        
        return key_pages
    
    def _aggregate_data(self) -> Dict:
        """Aggregate data from all crawled pages."""
        all_emails = set()
        all_phones = set()
        all_offerings = []
        all_social = {}
        all_signals = {}
        address = ""
        company_name = ""
        tagline = ""
        description = ""
        
        for page_data in self.pages_data:
            parser = page_data['parser']
            
            # Emails and phones
            all_emails.update(parser.get_emails())
            all_phones.update(parser.get_phones())
            
            # Social links
            social = parser.get_social_links()
            all_social.update(social)
            
            # Offerings
            all_offerings.extend(parser.extract_offerings())
            
            # Signals
            signals = parser.detect_signals()
            for key, value in signals.items():
                if value:
                    all_signals[key] = True
            
            # Address (from contact page preferably)
            if not address and 'contact' in page_data['url'].lower():
                address = parser.get_address()
            
            # Company name and tagline (from homepage)
            if page_data['url'] == self.base_url:
                title = parser.get_title()
                # Try to extract company name from title
                if title:
                    # Usually format: "Company Name | Tagline" or "Company Name - Description"
                    parts = title.split('|')[0].split('-')[0].split('–')[0]
                    company_name = clean_text(parts)
                tagline = parser.get_tagline()
                description = parser.get_meta_description()
        
        # If no address found on contact, try other pages
        if not address:
            for page_data in self.pages_data:
                address = page_data['parser'].get_address()
                if address:
                    break
        
        return {
            'company_name': company_name or self.domain,
            'tagline': tagline,
            'description': description,
            'emails': list(all_emails),
            'phones': list(all_phones),
            'address': address,
            'social_links': all_social,
            'offerings': list(set(all_offerings))[:15],
            'signals': all_signals
        }
    
    def extract(self) -> Dict:
        """
        Main extraction method.
        Crawls the website and returns structured company profile.
        """
        start_time = time.time()
        
        # Fetch homepage first
        homepage_html = self._fetch_page(self.base_url)
        
        if not homepage_html:
            return {
                'success': False,
                'error': 'Could not fetch homepage',
                'errors': self.errors,
                'url': self.base_url,
                'timestamp': get_timestamp()
            }
        
        self.visited_urls.add(self.base_url)
        homepage_parser = PageParser(homepage_html, self.base_url)
        self.pages_data.append({
            'url': self.base_url,
            'parser': homepage_parser
        })
        
        # Discover and crawl additional pages
        pages_to_visit = self._discover_pages(homepage_parser)
        
        for url in pages_to_visit:
            if len(self.visited_urls) >= self.MAX_PAGES:
                break
            
            if url in self.visited_urls:
                continue
            
            time.sleep(self.DELAY_BETWEEN_REQUESTS)
            
            html = self._fetch_page(url)
            if html:
                self.visited_urls.add(url)
                parser = PageParser(html, url)
                self.pages_data.append({
                    'url': url,
                    'parser': parser
                })
        
        # Aggregate all data
        aggregated = self._aggregate_data()
        key_pages = self._detect_key_pages()
        
        # Build final output
        profile = {
            'success': True,
            'identity': {
                'company_name': aggregated['company_name'],
                'website_url': self.base_url,
                'tagline': aggregated['tagline'] or 'NOT_FOUND'
            },
            'business_summary': {
                'description': aggregated['description'] or 'NOT_FOUND',
                'primary_offerings': aggregated['offerings'] if aggregated['offerings'] else ['NOT_FOUND'],
                'target_segments': 'REQUIRES_MANUAL_REVIEW'
            },
            'evidence': {
                'key_pages_detected': key_pages,
                'signals_found': aggregated['signals'],
                'social_links': aggregated['social_links'] if aggregated['social_links'] else {'status': 'NOT_FOUND'}
            },
            'contact': {
                'emails': aggregated['emails'] if aggregated['emails'] else ['NOT_FOUND'],
                'phones': aggregated['phones'] if aggregated['phones'] else ['NOT_FOUND'],
                'address': aggregated['address'] or 'NOT_FOUND',
                'contact_page': key_pages.get('contact', 'NOT_FOUND')
            },
            'hiring': {
                'careers_page': key_pages.get('careers', 'NOT_FOUND'),
                'roles_detected': 'REQUIRES_MANUAL_REVIEW'
            },
            'metadata': {
                'timestamp': get_timestamp(),
                'pages_crawled': list(self.visited_urls),
                'total_pages': len(self.visited_urls),
                'crawl_duration_seconds': round(time.time() - start_time, 2),
                'errors': self.errors if self.errors else ['NONE']
            }
        }
        
        return profile
