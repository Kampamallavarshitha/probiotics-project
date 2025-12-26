#!/usr/bin/env python3
"""
Company Profile Scraper - Entry Point
Run: python run.py <url>
"""

import sys
import json
from scraper.main import scrape_company, print_profile


def main():
    if len(sys.argv) < 2:
        print("\n" + "="*50)
        print("🏢 COMPANY PROFILE SCRAPER")
        print("="*50)
        print("\nUsage: python run.py <website_url>")
        print("\nExamples:")
        print("  python run.py https://stripe.com")
        print("  python run.py notion.so")
        print("  python run.py www.freshworks.com")
        print("\nOutput: Structured JSON saved to /outputs folder")
        print("="*50 + "\n")
        return
    
    url = sys.argv[1]
    profile = scrape_company(url)
    print_profile(profile)


if __name__ == "__main__":
    main()
