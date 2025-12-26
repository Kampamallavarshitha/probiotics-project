"""
HTML parsing and content extraction logic.
"""

import re
from bs4 import BeautifulSoup
from .utils import clean_text, extract_emails, extract_phones, find_social_links


class PageParser:
    """Parse individual HTML pages and extract structured data."""
    
    def __init__(self, html: str, url: str):
        self.soup = BeautifulSoup(html, 'lxml')
        self.url = url
        self.text_content = self._get_text_content()
    
    def _get_text_content(self) -> str:
        """Extract all visible text from page."""
        # Remove script and style elements
        for element in self.soup(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()
        return clean_text(self.soup.get_text())
    
    def get_title(self) -> str:
        """Extract page title."""
        title_tag = self.soup.find('title')
        if title_tag:
            return clean_text(title_tag.get_text())
        h1 = self.soup.find('h1')
        if h1:
            return clean_text(h1.get_text())
        return ""
    
    def get_meta_description(self) -> str:
        """Extract meta description."""
        meta = self.soup.find('meta', attrs={'name': 'description'})
        if meta and meta.get('content'):
            return clean_text(meta['content'])
        return ""
    
    def get_tagline(self) -> str:
        """Try to extract company tagline."""
        # Check meta description first
        meta_desc = self.get_meta_description()
        if meta_desc and len(meta_desc) < 150:
            return meta_desc
        
        # Look for common tagline patterns
        hero = self.soup.find(['h1', 'h2'], class_=re.compile(r'hero|tagline|headline', re.I))
        if hero:
            return clean_text(hero.get_text())[:150]
        
        # Check first significant paragraph
        for p in self.soup.find_all('p')[:3]:
            text = clean_text(p.get_text())
            if 20 < len(text) < 150:
                return text
        
        return ""
    
    def get_all_links(self) -> list:
        """Extract all links from page."""
        links = []
        for a in self.soup.find_all('a', href=True):
            href = a['href']
            text = clean_text(a.get_text())
            links.append({'href': href, 'text': text})
        return links
    
    def get_emails(self) -> list:
        """Extract emails from page."""
        return extract_emails(str(self.soup))
    
    def get_phones(self) -> list:
        """Extract phone numbers from page."""
        return extract_phones(self.text_content)
    
    def get_address(self) -> str:
        """Try to extract physical address."""
        # Look for address tags
        addr = self.soup.find('address')
        if addr:
            return clean_text(addr.get_text())
        
        # Look for common address patterns
        address_patterns = [
            r'\d+\s+[\w\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd)[\w\s,]+\d{5}',
            r'[\w\s]+,\s*[\w\s]+,\s*\d{5,6}'
        ]
        
        for pattern in address_patterns:
            match = re.search(pattern, self.text_content, re.I)
            if match:
                return match.group(0)
        
        return ""
    
    def get_social_links(self) -> dict:
        """Extract social media links."""
        return find_social_links(self.soup, self.url)
    
    def detect_signals(self) -> dict:
        """Detect business signals on the page."""
        signals = {
            'has_clients': False,
            'has_testimonials': False,
            'has_case_studies': False,
            'has_certifications': False,
            'has_awards': False,
            'has_team_info': False
        }
        
        text_lower = self.text_content.lower()
        
        if any(word in text_lower for word in ['our clients', 'trusted by', 'customers include']):
            signals['has_clients'] = True
        
        if any(word in text_lower for word in ['testimonial', 'what our customers say', 'reviews']):
            signals['has_testimonials'] = True
        
        if any(word in text_lower for word in ['case study', 'case studies', 'success story']):
            signals['has_case_studies'] = True
        
        if any(word in text_lower for word in ['certified', 'certification', 'iso', 'compliance']):
            signals['has_certifications'] = True
        
        if any(word in text_lower for word in ['award', 'recognition', 'honored']):
            signals['has_awards'] = True
        
        if any(word in text_lower for word in ['our team', 'leadership', 'management', 'founders']):
            signals['has_team_info'] = True
        
        return signals
    
    def extract_offerings(self) -> list:
        """Try to extract products/services list."""
        offerings = []
        
        # Look for product/service sections
        for heading in self.soup.find_all(['h2', 'h3', 'h4']):
            text = clean_text(heading.get_text())
            if any(word in text.lower() for word in ['product', 'service', 'solution', 'offering']):
                # Get sibling list items
                ul = heading.find_next('ul')
                if ul:
                    for li in ul.find_all('li')[:10]:
                        item = clean_text(li.get_text())
                        if item and len(item) < 100:
                            offerings.append(item)
        
        # If no structured list, look for cards/sections
        if not offerings:
            for card in self.soup.find_all(class_=re.compile(r'product|service|card', re.I))[:8]:
                title = card.find(['h3', 'h4', 'h5'])
                if title:
                    text = clean_text(title.get_text())
                    if text and len(text) < 80:
                        offerings.append(text)
        
        return list(set(offerings))[:10]
