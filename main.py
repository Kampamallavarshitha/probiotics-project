"""
Main entry point for the company scraper.
"""

import json
import sys
import os
from datetime import datetime

from .extractor import CompanyExtractor


def scrape_company(url: str, output_dir: str = "outputs") -> dict:
    """
    Scrape a company website and return structured profile.
    
    Args:
        url: Company website URL
        output_dir: Directory to save JSON output
    
    Returns:
        Structured company profile dictionary
    """
    print(f"\n{'='*60}")
    print(f"🔍 Starting scrape for: {url}")
    print(f"{'='*60}\n")
    
    extractor = CompanyExtractor(url)
    profile = extractor.extract()
    
    if profile.get('success'):
        print(f"✅ Successfully extracted profile")
        print(f"   Pages crawled: {profile['metadata']['total_pages']}")
        print(f"   Duration: {profile['metadata']['crawl_duration_seconds']}s")
        
        if profile['metadata']['errors'] != ['NONE']:
            print(f"   ⚠️  Warnings: {len(profile['metadata']['errors'])}")
    else:
        print(f"❌ Extraction failed: {profile.get('error', 'Unknown error')}")
    
    # Save to file
    os.makedirs(output_dir, exist_ok=True)
    
    # Create filename from domain
    domain = profile.get('identity', {}).get('website_url', url)
    safe_name = domain.replace('https://', '').replace('http://', '').replace('/', '_')
    filename = f"{safe_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    filepath = os.path.join(output_dir, filename)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(profile, f, indent=2, ensure_ascii=False)
    
    print(f"\n📁 Output saved to: {filepath}")
    
    return profile


def print_profile(profile: dict):
    """Pretty print the company profile."""
    print("\n" + "="*60)
    print("📋 COMPANY PROFILE")
    print("="*60)
    
    print(json.dumps(profile, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m scraper.main <url>")
        print("Example: python -m scraper.main https://example.com")
        sys.exit(1)
    
    url = sys.argv[1]
    profile = scrape_company(url)
    print_profile(profile)
