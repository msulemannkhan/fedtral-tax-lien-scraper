#!/usr/bin/env python3
"""
Mecklenburg County Register of Deeds Scraper
Opens the Mecklenburg County Register of Deeds website for 5 seconds and closes.
"""

import os
import sys
import time
import json
import logging
import re
import requests
from datetime import datetime
from typing import Optional, List, Dict, Any

# Selenium imports
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, WebDriverException

# Undetected Chrome Driver
import undetected_chromedriver as uc

# BeautifulSoup for HTML parsing
from bs4 import BeautifulSoup

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('meckrmod_scraper.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)





class MeckrmodScraper:
    """Scraper for Mecklenburg County Register of Deeds website."""
    
    def __init__(self):
        self.driver: Optional[webdriver.Chrome] = None
        self.target_url = "https://meckrod.manatron.com/RealEstate/SearchEntry.aspx"
        self.visit_duration = 5  # seconds
        
    def setup_undetectable_driver(self) -> Optional[webdriver.Chrome]:
        """Set up undetectable Chrome WebDriver with optimal settings."""
        try:
            logger.info("Setting up undetectable Chrome WebDriver...")
            
            # Chrome options for stealth (compatible with undetected-chromedriver)
            options = uc.ChromeOptions()
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_argument('--disable-extensions')
            options.add_argument('--disable-plugins')
            options.add_argument('--window-size=1920,1080')
            options.add_argument('--start-maximized')
            
            # Enable logging and debugging for network monitoring  
            options.add_argument('--enable-logging')
            options.add_argument('--log-level=0')
            options.add_argument('--remote-debugging-port=9222')
            
            # Enable performance logging for CDP network monitoring
            options.set_capability('goog:loggingPrefs', {
                'performance': 'ALL',
                'browser': 'ALL'
            })
            
            # Create undetected Chrome driver
            driver = uc.Chrome(options=options)
            
            # Enable comprehensive CDP monitoring after driver creation
            try:
                driver.execute_cdp_cmd('Performance.enable', {})
                driver.execute_cdp_cmd('Network.enable', {})
                driver.execute_cdp_cmd('Network.clearBrowserCache', {})
                logger.info("Enhanced CDP network monitoring enabled successfully")
            except Exception as e:
                logger.warning(f"Could not enable network monitoring: {e}")
            
            # Execute script to remove webdriver property
            driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            logger.info("Chrome WebDriver ready at 1920x1080")
            return driver
            
        except Exception as e:
            logger.error(f"Failed to setup Chrome WebDriver: {e}")
            return None
    
    def handle_cookie_banners(self) -> None:
        """Handle cookie banners and popups."""
        try:
            time.sleep(1)
            candidates = [
                'button[aria-label*="close"]',
                'button[title*="close"]',
                'button:contains("Accept")',
                'button:contains("Agree")',
                'button:contains("OK")',
                'button:contains("Continue")',
                'button:contains("Dismiss")',
                'button:contains("Maybe later")',
                '.modal button[class*="close"]',
                '.popup button[class*="close"]',
            ]
            for selector in candidates:
                try:
                    if ':contains(' in selector:
                        text = selector.split(':contains("')[1].split('")')[0]
                        elements = self.driver.execute_script(f"""
                            return Array.from(document.querySelectorAll('button')).filter(btn => 
                                btn.textContent.toLowerCase().includes('{text.lower()}') && btn.offsetParent !== null
                            );
                        """)
                        if elements:
                            elements[0].click()
                            time.sleep(0.5)
                            break
                    else:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        for element in elements:
                            if element.is_displayed() and element.is_enabled():
                                element.click()
                                time.sleep(0.5)
                                break
                        if elements:
                            break
                except Exception:
                    continue

            # ESC fallback
            try:
                self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
                time.sleep(0.5)
            except Exception:
                pass
        except Exception as e:
            logger.info(f'Cookie banner handling note: {e}')

    def handle_optly_geo_modal(self) -> None:
        """Handle the optly geo modal popup with multiple fallback strategies."""
        try:
            time.sleep(1)
            modal = self.driver.find_elements(By.CSS_SELECTOR, '.optly-geo-modal-container.optly-modal-open')
            if modal:
                # Strategy 1: Try the close button first
                try:
                    close_btns = self.driver.find_elements(By.CSS_SELECTOR, '.optly-modal-close .ot-close-icon')
                    if close_btns:
                        close_btns[0].click()
                        time.sleep(0.5)
                        print("Closed geo modal popup via close button")
                        return
                except Exception:
                    pass
                
                # Strategy 2: Try the "NO THANKS" button as fallback
                try:
                    no_thanks = self.driver.find_elements(By.CSS_SELECTOR, 'button.optly-country-continue')
                    if no_thanks:
                        no_thanks[0].click()
                        time.sleep(0.5)
                        print("Closed geo modal popup via NO THANKS button")
                        return
                except Exception:
                    pass
                
                # Strategy 3: Try JavaScript click on NO THANKS button
                try:
                    no_thanks = self.driver.find_elements(By.CSS_SELECTOR, 'button.optly-country-continue')
                    if no_thanks:
                        self.driver.execute_script("arguments[0].click();", no_thanks[0])
                        time.sleep(0.5)
                        print("Closed geo modal popup via JavaScript click on NO THANKS")
                        return
                except Exception:
                    pass
                    
        except Exception as e:
            logger.info(f'Geo modal handling note: {e}')

    def handle_suggestion_popups(self) -> None:
        """Handle suggestion/newsletter/chat popups that may obstruct interactions."""
        try:
            time.sleep(1)
            candidates = [
                'button[aria-label*="close"]',
                'button[title*="close"]',
                'button:contains("No thanks")',
                'button:contains("Not now")',
                'button:contains("Dismiss")',
                'button:contains("Maybe later")',
                '.modal button[class*="close"]',
                '.popup button[class*="close"]',
            ]
            for selector in candidates:
                try:
                    if ':contains(' in selector:
                        text = selector.split(':contains("')[1].split('")')[0]
                        elements = self.driver.execute_script(f"""
                            return Array.from(document.querySelectorAll('button')).filter(btn => 
                                btn.textContent.toLowerCase().includes('{text.lower()}') && btn.offsetParent !== null
                            );
                        """)
                        if elements:
                            elements[0].click()
                            time.sleep(0.5)
                            break
                    else:
                        els = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        for el in els:
                            if el.is_displayed() and el.is_enabled():
                                el.click()
                                time.sleep(0.5)
                                break
                        if els:
                            break
                except Exception:
                    continue
        except Exception as e:
            logger.info(f'Suggestion popup handling note: {e}')

    def visit_website(self) -> None:
        """Visit the Mecklenburg County Register of Deeds website and handle disclaimer."""
        try:
            logger.info(f"Opening website: {self.target_url}")
            self.driver.get(self.target_url)
            
            # Wait for page to load
            time.sleep(2)
            
            # Handle any popups that might appear
            self.handle_cookie_banners()
            self.handle_optly_geo_modal()
            self.handle_suggestion_popups()
            
            # Get initial page title and basic info
            page_title = self.driver.title
            current_url = self.driver.current_url
            
            print(f"\n--- Initial Website Information ---")
            print(f"Title: {page_title}")
            print(f"URL: {current_url}")
            print(f"Initial wait: {self.visit_duration} seconds")
            print("--------------------------------\n")
            
            # Wait for specified duration
            logger.info(f"Waiting for {self.visit_duration} seconds...")
            time.sleep(self.visit_duration)
            
            # Click on disclaimer acknowledgment link
            print("--- Clicking Disclaimer Acknowledgment ---")
            try:
                # Try multiple strategies to find and click the disclaimer link
                disclaimer_clicked = False
                
                # Strategy 1: Find by ID
                try:
                    disclaimer_link = self.driver.find_element(By.ID, "cph1_lnkAccept")
                    if disclaimer_link and disclaimer_link.is_displayed():
                        disclaimer_link.click()
                        disclaimer_clicked = True
                        print("✅ Clicked disclaimer link via ID")
                except Exception as e:
                    logger.info(f"Strategy 1 failed: {e}")
                
                # Strategy 2: Find by text content
                if not disclaimer_clicked:
                    try:
                        disclaimer_link = self.driver.find_element(By.PARTIAL_LINK_TEXT, "Click here to acknowledge the disclaimer")
                        if disclaimer_link and disclaimer_link.is_displayed():
                            disclaimer_link.click()
                            disclaimer_clicked = True
                            print("✅ Clicked disclaimer link via text content")
                    except Exception as e:
                        logger.info(f"Strategy 2 failed: {e}")
                
                # Strategy 3: Find by CSS selector
                if not disclaimer_clicked:
                    try:
                        disclaimer_link = self.driver.find_element(By.CSS_SELECTOR, "div.homePageLinkButton a")
                        if disclaimer_link and disclaimer_link.is_displayed():
                            disclaimer_link.click()
                            disclaimer_clicked = True
                            print("✅ Clicked disclaimer link via CSS selector")
                    except Exception as e:
                        logger.info(f"Strategy 3 failed: {e}")
                
                # Strategy 4: JavaScript click
                if not disclaimer_clicked:
                    try:
                        self.driver.execute_script("document.getElementById('cph1_lnkAccept').click();")
                        disclaimer_clicked = True
                        print("✅ Clicked disclaimer link via JavaScript")
                    except Exception as e:
                        logger.info(f"Strategy 4 failed: {e}")
                
                if not disclaimer_clicked:
                    print("⚠️  Could not find or click disclaimer link")
                else:
                    print("----------------------------------------\n")
                    
                    # Wait for next page to load (10 seconds)
                    print("--- Waiting for Next Page Load ---")
                    logger.info("Waiting 10 seconds for next page to load...")
                    time.sleep(10)
                    
                    # Get updated page information
                    new_page_title = self.driver.title
                    new_url = self.driver.current_url
                    
                    print(f"New Title: {new_page_title}")
                    print(f"New URL: {new_url}")
                    print("--------------------------------\n")
                    
                    # Check if we're on the search entry page, if not navigate to it
                    if "SearchEntry" not in new_url:
                        print("⚠️  Not on search entry page, navigating to it...")
                        try:
                            self.driver.get("https://meckrod.manatron.com/RealEstate/SearchEntry.aspx")
                            time.sleep(3)
                            print(f"✅ Navigated to search entry page: {self.driver.current_url}")
                        except Exception as e:
                            print(f"❌ Could not navigate to search entry page: {e}")
                            return
                    
                    # Set date range via UI pick list: Select Date Range -> This Week
                    try:
                        print("--- Setting Date Range: This Week ---")
                        date_range_set = False
                        
                        # Step 1: Click the date range image to open the menu
                        try:
                            # Look for the specific image that triggers the date range menu
                            date_img = self.driver.find_element(By.CSS_SELECTOR, 'img[alt="common date ranges"][title*="Click here for common date ranges"]')
                            if date_img and date_img.is_displayed():
                                date_img.click()
                                time.sleep(1)  # Wait for menu to appear
                                print("✅ Clicked date range image to open menu")
                            else:
                                # Fallback: try clicking the hint container
                                hint = self.driver.find_element(By.ID, 'REEntryDateRangeHint')
                                if hint and hint.is_displayed():
                                    hint.click()
                                    time.sleep(1)
                                    print("✅ Clicked date range hint to open menu")
                                else:
                                    # Final fallback: try clicking the label
                                    label = self.driver.find_element(By.ID, 'cphNoMargin_f_Label1')
                                    if label and label.is_displayed():
                                        label.click()
                                        time.sleep(1)
                                        print("✅ Clicked date range label to open menu")
                        except Exception as e:
                            print(f"⚠️  Could not click date range trigger: {e}")
                        
                        # Step 2: Look for the Infragistics vertical menu and click "This Week"
                        if not date_range_set:
                            try:
                                # Wait a bit more for the menu to fully appear
                                time.sleep(0.5)
                                
                                # Debug: Check what menu elements are available
                                print("🔍 Looking for date range menu...")
                                
                                # Look for the specific Infragistics menu structure
                                menu_items = self.driver.find_elements(By.CSS_SELECTOR, 'ul.igdm_MenuGroupVerticalRoot li.igdm_MenuItemVerticalRoot')
                                print(f"🔍 Found {len(menu_items)} menu items")
                                
                                for i, item in enumerate(menu_items):
                                    try:
                                        # Find the span containing the text
                                        span = item.find_element(By.CSS_SELECTOR, 'span')
                                        text = span.text.strip() if span else ""
                                        print(f"🔍 Menu item {i}: '{text}'")
                                        
                                        if 'This Week' in text:
                                            # Click the link inside the menu item
                                            link = item.find_element(By.CSS_SELECTOR, 'a.igdm_MenuItemVerticalRootLink')
                                            if link and link.is_displayed():
                                                try:
                                                    link.click()
                                                    date_range_set = True
                                                    print("✅ Selected 'This Week' from date range menu")
                                                    break
                                                except Exception as e:
                                                    print(f"⚠️  Link click failed: {e}")
                                                    # Fallback: click the span
                                                    try:
                                                        span.click()
                                                        date_range_set = True
                                                        print("✅ Selected 'This Week' from date range menu (via span)")
                                                        break
                                                    except Exception as e2:
                                                        print(f"⚠️  Span click failed: {e2}")
                                    except Exception as e:
                                        print(f"⚠️  Error processing menu item {i}: {e}")
                                        continue
                                
                                # Alternative: Look for any element containing "This Week" text in a menu context
                                if not date_range_set:
                                    print("🔍 Trying alternative method...")
                                    candidates = self.driver.find_elements(By.XPATH, "//ul[contains(@class, 'igdm_MenuGroupVerticalRoot')]//span[normalize-space(text())='This Week']")
                                    print(f"🔍 Found {len(candidates)} 'This Week' candidates")
                                    
                                    for candidate in candidates:
                                        try:
                                            if candidate.is_displayed():
                                                # Try to click the parent link
                                                parent_link = candidate.find_element(By.XPATH, "./ancestor::a")
                                                parent_link.click()
                                                date_range_set = True
                                                print("✅ Selected 'This Week' from date range menu (alternative method)")
                                                break
                                        except Exception as e:
                                            print(f"⚠️  Alternative method failed: {e}")
                                            continue
                                
                                # Final fallback: Look for any clickable element with "This Week" text
                                if not date_range_set:
                                    print("🔍 Trying final fallback...")
                                    all_elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'This Week')]")
                                    print(f"🔍 Found {len(all_elements)} elements containing 'This Week'")
                                    
                                    for el in all_elements:
                                        try:
                                            if el.is_displayed() and el.is_enabled():
                                                el.click()
                                                date_range_set = True
                                                print("✅ Selected 'This Week' (final fallback)")
                                                break
                                        except Exception as e:
                                            continue
                                
                            except Exception as e:
                                print(f"⚠️  Could not find/click 'This Week' menu item: {e}")
                        
                        if not date_range_set:
                            print("⚠️  Could not set date range to 'This Week'; proceeding without change.")
                    except Exception as e:
                        print(f"❌ Error setting date range: {e}")
                    
                    # Select specific document type checkboxes
                    try:
                        print("--- Selecting Document Types ---")
                        # Target checkboxes: DEED, DEED OF TRUST, FORECLOSURE, LIEN
                        target_values = ['DEED', 'D/T', 'FCL', 'LIEN']
                        selected_count = 0
                        
                        for value in target_values:
                            try:
                                # Find checkbox by value attribute
                                checkbox = self.driver.find_element(By.CSS_SELECTOR, f'input[type="checkbox"][value="{value}"]')
                                if checkbox and not checkbox.is_selected():
                                    checkbox.click()
                                    selected_count += 1
                                    print(f"✅ Selected: {value}")
                                elif checkbox and checkbox.is_selected():
                                    print(f"✅ Already selected: {value}")
                                    selected_count += 1
                            except Exception as e:
                                print(f"⚠️  Could not find/select {value}: {e}")
                        
                        print(f"✅ Selected {selected_count}/4 document types")
                    except Exception as e:
                        print(f"❌ Error selecting document types: {e}")
                    
                    # Click Search button
                    try:
                        print("--- Clicking Search Button ---")
                        search_clicked = False
                        
                        # Strategy 1: Find by ID
                        try:
                            search_btn = self.driver.find_element(By.ID, 'cphNoMargin_SearchButtons2_btnSearch')
                            if search_btn and search_btn.is_displayed():
                                search_btn.click()
                                search_clicked = True
                                print("✅ Clicked search button via ID")
                        except Exception as e:
                            logger.info(f"Search strategy 1 failed: {e}")
                        
                        # Strategy 2: Find by name attribute
                        if not search_clicked:
                            try:
                                search_btn = self.driver.find_element(By.NAME, 'ctl00$cphNoMargin$SearchButtons2$btnSearch')
                                if search_btn and search_btn.is_displayed():
                                    search_btn.click()
                                    search_clicked = True
                                    print("✅ Clicked search button via name")
                            except Exception as e:
                                logger.info(f"Search strategy 2 failed: {e}")
                        
                        # Strategy 3: Find by CSS selector
                        if not search_clicked:
                            try:
                                search_btn = self.driver.find_element(By.CSS_SELECTOR, 'input[type="submit"][value="Search"]')
                                if search_btn and search_btn.is_displayed():
                                    search_btn.click()
                                    search_clicked = True
                                    print("✅ Clicked search button via CSS selector")
                            except Exception as e:
                                logger.info(f"Search strategy 3 failed: {e}")
                        
                        # Strategy 4: JavaScript click
                        if not search_clicked:
                            try:
                                self.driver.execute_script("document.getElementById('cphNoMargin_SearchButtons2_btnSearch').click();")
                                search_clicked = True
                                print("✅ Clicked search button via JavaScript")
                            except Exception as e:
                                logger.info(f"Search strategy 4 failed: {e}")
                        
                        if not search_clicked:
                            print("⚠️  Could not find or click search button")
                        else:
                            print("✅ Search button clicked successfully")
                            
                            # Wait for search results page to load (10 seconds)
                            print("--- Waiting for Search Results ---")
                            logger.info("Waiting 10 seconds for search results to load...")
                            time.sleep(10)
                            
                            # Get updated page information
                            results_title = self.driver.title
                            results_url = self.driver.current_url
                            
                            print(f"Results Title: {results_title}")
                            print(f"Results URL: {results_url}")
                            
                            # Extract search results content
                            try:
                                # Get page HTML and create BeautifulSoup object
                                html = self.driver.page_source
                                soup = BeautifulSoup(html, 'html.parser')
                                
                                print("--- Page Soup Created Successfully ---")
                                print(f"Page title from soup: {soup.title.string if soup.title else 'No title'}")
                                print(f"Current URL: {self.driver.current_url}")
                                
                                # print("---------------------------- SOUP ---------------------------")

                                # rows = soup.find_all("tr")

                                # results = []

                                # for row_index, row in enumerate(rows, start=1):
                                #     if row_index < 20 or row_index > 40:
                                #         continue

                                #     cells = row.find_all(["td", "th"])
                                #     if not cells:
                                #         continue

                                #     def cell_text(idx):
                                #         return cells[idx].get_text(strip=True) if len(cells) > idx else ""

                                #     # Build Instrument # & Book-Page from cells 6+7+8
                                #     instrument = f"{cell_text(5)} {cell_text(6)} -{cell_text(7)}"

                                #     data = {
                                #         "Count": cell_text(0),                          # Cell 1
                                #         "Global_Image_Id": cell_text(23),               # Cell 24
                                #         "Image_URL": f"https://meckrod.manatron.com/RealEstate/SearchResults.aspx?global_id={cell_text(23)}&type=img",
                                #         "Instrument # & Book-Page": instrument,         # Cells 6+7+8
                                #         "Date Filed": cell_text(8),                     # Cell 9
                                #         "Document Type": cell_text(9),                  # Cell 10
                                #         "Party Name & Reverse Party Name": cell_text(11),  # Cell 12
                                #         "Legal Description": cell_text(18),             # Cell 19
                                #         "Status": cell_text(19),                        # Cell 20
                                #     }

                                #     results.append(data)

                                # print(json.dumps({"search_results": results}, indent=2))
                                        
                                # print("----------------------------- SOUP ----------------------------")
                                # rows = soup.find_all("tr")

                                # # Start from row 20 (index 19 because Python is 0-based)
                                # for row_index, row in enumerate(rows, start=1):
                                #     if row_index < 20:
                                #         continue

                                #     row_type = row.get("type", "N/A")
                                #     print(f"--- Row {row_index} (type={row_type}) ---")

                                #     cells = row.find_all(["td", "th"])
                                #     for cell_index, cell in enumerate(cells, start=1):
                                #         cell_type = cell.get("type", "N/A")

                                #         # Try to generate a "unique identifier"
                                #         if cell.has_attr("id"):
                                #             unique = f"id:{cell['id']}"
                                #         elif cell.has_attr("name"):
                                #             unique = f"name:{cell['name']}"
                                #         elif cell.has_attr("class"):
                                #             unique = f"class:{'.'.join(cell['class'])}"
                                #         elif cell.has_attr("x"):  # from your HTML pattern
                                #             unique = f"x:{cell['x']}:val:{cell.get_text(strip=True) or repr(cell.string)}"
                                #         else:
                                #             unique = "N/A"

                                #         # Extract text
                                #         text = cell.get_text(strip=True)

                                #         # Check for <a> tags (links)
                                #         links = [a["href"] for a in cell.find_all("a", href=True)]
                                #         if links:
                                #             print(f"Cell {cell_index} (type={cell_type}, unique={unique}): {text} [links: {links}]")
                                #         else:
                                #             print(f"Cell {cell_index} (type={cell_type}, unique={unique}): {text}")

                                # # Look for any tables or data containers
                                # tables = soup.find_all('table')
                                # print(f"Found {len(tables)} tables on the page")
                                
                                # # Look for divs with common table-like IDs
                                # table_divs = soup.find_all('div', {'id': lambda x: x and ('table' in x.lower() or 'grid' in x.lower() or 'results' in x.lower())})
                                # print(f"Found {len(table_divs)} divs with table/grid/results in ID")
                                
                                # # Look for the specific results table we're targeting
                                # target_table = soup.find('div', {'id': 'ctl00_ctl00_cphNoMargin_cphNoMargin_g_G1_ctl00'})
                                # if target_table:
                                #     print("✅ Found target results table!")
                                # else:
                                #     print("❌ Target results table not found")
                                
                                # # Look for any Infragistics grid elements
                                # ig_grids = soup.find_all(['div', 'table'], {'class': lambda x: x and 'ig' in str(x).lower()})
                                # print(f"Found {len(ig_grids)} Infragistics grid elements")
                                
                                # # Look for any elements with 'data-ig' attributes
                                # data_ig_elements = soup.find_all(attrs={'data-ig': True})
                                # print(f"Found {len(data_ig_elements)} elements with data-ig attributes")
                                
                                # # Print first few data-ig elements for debugging
                                # for i, elem in enumerate(data_ig_elements[:5]):
                                #     print(f"  Element {i+1}: {elem.name} with data-ig='{elem.get('data-ig')}'")
                                
                                # # Look for any tr elements (table rows)
                                # tr_elements = soup.find_all('tr')
                                # print(f"Found {len(tr_elements)} tr elements")
                                
                                # # Look for any td elements (table cells)
                                # td_elements = soup.find_all('td')
                                # print(f"Found {len(td_elements)} td elements")
                                
                                # # Print page content preview
                                # main_content = soup.find('main') or soup.find('body')
                                # if main_content:
                                #     text_content = main_content.get_text(strip=True)[:1000]  # First 1000 chars
                                #     print(f"\nPage content preview: {text_content}...")
                                
                                # Extract table data from search results
                                self.extract_search_results_with_pagination(html, soup)
                                
                            except Exception as e:
                                logger.info(f"Could not extract search results content: {e}")
                    
                    except Exception as e:
                        print(f"❌ Error clicking search button: {e}")
                    
                    # Extract updated page content
                    try:
                        html = self.driver.page_source
                        soup = BeautifulSoup(html, 'html.parser')
                        
                        # Extract some basic information from the new page
                        main_content = soup.find('main') or soup.find('body')
                        if main_content:
                            text_content = main_content.get_text(strip=True)[:500]  # First 500 chars
                            # print(f"New page content preview: {text_content}...")
                            print("New page content loaded...")
                        
                    except Exception as e:
                        logger.info(f"Could not extract new page content: {e}")
                
            except Exception as e:
                logger.error(f"Error clicking disclaimer: {e}")
                print(f"❌ Error clicking disclaimer: {e}")
            
            # Clean up any invalid PDF files before finishing
            # self.cleanup_invalid_pdfs()
            logger.info("Website visit completed successfully")
            
        except TimeoutException:
            logger.error('Timeout waiting for page to load.')
        except WebDriverException as e:
            logger.error(f'WebDriver error: {e}')
        except Exception as e:
            logger.error(f'Unexpected error: {e}')
        finally:
            try:
                if self.driver:
                    self.driver.quit()
                    logger.info("Chrome WebDriver closed")
            except Exception:
                pass

    def extract_search_results_with_pagination(self, html: str, soup: BeautifulSoup):
        """Extract search results data with optimized pagination handling"""
        print("🔍 Extracting search results with optimized pagination handling...")
        
        all_extracted_data = []
        page_number = 1
        headers = ["Count", "Global_Image_Id", "Image_URL", "Instrument # & Book-Page", "Date Filed", "Document Type", "Party Name & Reverse Party Name", "Legal Description", "Status", "PDF_URL"]
        
        # Create the main JSON file that will be updated with each page
        main_json_file = self.initialize_json_file(headers)
        
        while True:
            print(f"\n📄 Processing Page {page_number}...")
            
            # Check if browser is still alive
            try:
                current_url = self.driver.current_url
                print(f"🔍 Current URL: {current_url}")
            except Exception as e:
                print(f"⚠️ Browser window is closed, stopping pagination: {e}")
                break
            
            # Step 1: Extract JSON data from current page
            print("🔄 Step 1: Extracting JSON data from current page...")
            extracted_data = self.extract_search_results_data(html, soup)
            
            if extracted_data:
                print(f"✅ Page {page_number} JSON extraction successful: {len(extracted_data)} records")
                
                # Append current page data to the main JSON file immediately
                self.append_to_json_file(main_json_file, extracted_data, page_number)
                all_extracted_data.extend(extracted_data)
                
                # Step 2: Download ALL PDFs for this page via single navigation
                print(f"🔄 Step 2: Downloading ALL PDFs for page {page_number} via single navigation...")
                self.download_all_pdfs_for_page(extracted_data, page_number)
                
            else:
                print(f"⚠️ Page {page_number} JSON extraction failed")
            
            # Step 3: Navigate to next page (if available)
            print(f"🔄 Step 3: Navigating to next page...")
            next_page_success = self.navigate_to_next_page(page_number)
            
            if next_page_success:
                # Get updated page content for next iteration
                html = self.driver.page_source
                soup = BeautifulSoup(html, 'html.parser')
                page_number += 1
                
                # Verify we're still on a valid results page
                try:
                    current_url = self.driver.current_url
                    if "SearchResults.aspx" not in current_url:
                        print("⚠️ No longer on search results page, stopping pagination")
                        break
                except:
                    print("⚠️ Error checking current URL, stopping pagination")
                    break
            else:
                print("⚠️ No more pages available, pagination complete")
                break
        
        # Finalize the JSON file with complete data
        if all_extracted_data:
            print(f"\n🎯 Pagination complete! Total records extracted: {len(all_extracted_data)}")
            self.finalize_json_file(main_json_file, all_extracted_data, page_number - 1)
        else:
            print("⚠️ No data extracted from any page")

    def download_all_pdfs_for_page(self, extracted_data: list, page_number: int):
        """Download all PDFs for current page via single navigation to iframe interface"""
        try:
            print(f"📥 Starting optimized PDF download for page {page_number} with {len(extracted_data)} records...")
            
            if not extracted_data:
                print(f"⚠️ No extracted data for page {page_number}, skipping PDF download")
                return
            
            # Get the first result to access the PDF interface (any result works since dropdown has all)
            first_result = extracted_data[0]
            first_global_id = first_result.get("Global_Image_Id", "")
            
            if not first_global_id:
                print(f"⚠️ No Global_Image_Id found for first result on page {page_number}")
                return
            
            # Construct the image URL for the first result
            image_url = f"https://meckrod.manatron.com/RealEstate/SearchResults.aspx?global_id={first_global_id}&type=img"
            print(f"🔗 Opening PDF interface in new tab via: {image_url}")
            
            # Store original window handle
            original_window = self.driver.current_window_handle

            # OPEN NEW TAB IN SAME WINDOW - Safe approach
            print(f"🔄 Opening new tab in same window...")
            
            try:
                # Method 1: Use Ctrl+T to open new tab in same window
                from selenium.webdriver.common.keys import Keys
                from selenium.webdriver.common.action_chains import ActionChains
                
                print(f"🔄 Using Ctrl+T to open new tab in same window...")
                actions = ActionChains(self.driver)
                actions.key_down(Keys.CONTROL).send_keys('t').key_up(Keys.CONTROL).perform()
                time.sleep(2)
                
                # Switch to the new tab
                all_windows = self.driver.window_handles
                print(f"🔍 Available windows: {len(all_windows)}")
                
                if len(all_windows) > 1:
                    new_tab = [w for w in all_windows if w != original_window][0]
                    self.driver.switch_to.window(new_tab)
                    print(f"✅ Switched to new tab in same window")
                    
                    # Navigate to PDF interface in the new tab
                    print(f"🔗 Navigating to PDF interface: {image_url}")
                    self.driver.get(image_url)
                    time.sleep(10)
                    print(f"✅ Successfully opened PDF interface in new tab")
                else:
                    raise Exception("New tab did not open")
                    
            except Exception as e:
                print(f"⚠️ Ctrl+T method failed: {e}, trying JavaScript fallback...")
                
                # Fallback: Use JavaScript to open in same window
                try:
                    self.driver.execute_script(f"window.open('{image_url}', '_blank');")
                    time.sleep(3)
                    
                    all_windows = self.driver.window_handles
                    if len(all_windows) > 1:
                        new_tab = [w for w in all_windows if w != original_window][0]
                        self.driver.switch_to.window(new_tab)
                        print(f"✅ Switched to new tab (JavaScript fallback)")
                        time.sleep(10)
                    else:
                        raise Exception("JavaScript fallback failed")
                except Exception as e2:
                    print(f"⚠️ All methods failed: {e2}, using direct navigation")
                    self.driver.get(image_url)
                    time.sleep(10)
            
            
            # Look for iframe and switch to it
            try:
                iframe = self.driver.find_element(By.CSS_SELECTOR, 'iframe[src*="LTViewer.aspx"]')
                if iframe:
                    print(f"✅ Found LTViewer iframe, switching to it...")
                    self.driver.switch_to.frame(iframe)
                    
                    # Wait for iframe content to load
                    time.sleep(5)
                    
                    # Start multi-PDF extraction using enhanced button finding
                    print(f"🚀 Starting multi-PDF extraction for page {page_number}...")
                    
                    # Use the enhanced button finding to get the "Get Image Now" button
                    get_image_button = None
                    try:
                        # Use Strategy 1: Target Infragistics button structure
                        get_image_button = self.driver.find_element(By.CSS_SELECTOR, 'input#btnProcessNow[type="button"][value="Get Image Now"]')
                        print(f"✅ Found 'Get Image Now' button for page {page_number}")
                    except Exception as e:
                        print(f"⚠️ Could not find 'Get Image Now' button: {e}")
                        return
                    
                    if get_image_button:
                        print("Came into PDFs file extraction logic........")
                        # Call the multi-PDF extraction method
                        pdf_urls_downloaded = self.extract_multiple_pdfs_from_popup(f"page_{page_number}", get_image_button)
                        
                        if pdf_urls_downloaded:
                            print(f"🎉 Successfully downloaded {len(pdf_urls_downloaded)} PDFs for page {page_number}!")
                            
                            # Update the extracted_data with PDF URLs (map them back to results)
                            for i, pdf_url in enumerate(pdf_urls_downloaded):
                                if i < len(extracted_data):
                                    extracted_data[i]["PDF_URL"] = pdf_url
                        else:
                            print(f"⚠️ Multi-PDF extraction failed for page {page_number}")
                    
                    # Switch back to main content
                    self.driver.switch_to.default_content()
                    
                else:
                    print(f"⚠️ No LTViewer iframe found on page {page_number}")
                    
            except Exception as e:
                print(f"⚠️ Error processing iframe for page {page_number}: {e}")
                try:
                    self.driver.switch_to.default_content()
                except:
                    pass
            
            # IMPORTANT: Return to main search results tab after PDF processing
            try:
                print(f"🔄 Returning to main search results tab...")
                self.driver.switch_to.window(original_window)
                print(f"✅ Successfully returned to main search results tab")
                
                # Verify we're back on the search results page
                current_url = self.driver.current_url
                if "SearchResults.aspx" in current_url:
                    print(f"✅ Confirmed: Back on search results page")
                else:
                    print(f"⚠️ Warning: Not on search results page, current URL: {current_url}")
                    
            except Exception as e:
                print(f"⚠️ Error returning to main tab: {e}")
                # Try to get any available window
                try:
                    all_windows = self.driver.window_handles
                    if all_windows:
                        self.driver.switch_to.window(all_windows[0])
                        print(f"✅ Switched to first available window")
                except Exception as e2:
                    print(f"❌ Could not switch to any window: {e2}")
            
            print(f"✅ Completed PDF download process for page {page_number}")
            
        except Exception as e:
            print(f"❌ Error in download_all_pdfs_for_page for page {page_number}: {e}")
            # Ensure we're back to main page
            try:
                self.driver.back()
                time.sleep(3)
            except:
                pass

    def navigate_to_next_page(self, current_page_number: int):
        """Navigate to the next page and return success status"""
        try:
            print(f"🔄 Looking for next pagination button on page {current_page_number}...")
            
            # Try to find and click the next button
            next_button = None
            
            # Primary selector for next button
            try:
                next_button = self.driver.find_element(By.ID, "OptionsBar2_imgNext")
                if next_button and next_button.is_displayed() and next_button.is_enabled():
                    print(f"✅ Found next button (primary selector)")
                else:
                    next_button = None
            except Exception:
                pass
            
            # Try alternative selectors if primary failed
            if not next_button:
                alternative_selectors = [
                    'input[title="Next"]',
                    'input[src*="next"]',
                    'input[onclick*="changeSelect(1)"]',
                    'img[title="Next"]',
                    'a[title="Next"]'
                ]
                
                for selector in alternative_selectors:
                    try:
                        candidate = self.driver.find_element(By.CSS_SELECTOR, selector)
                        if candidate and candidate.is_displayed() and candidate.is_enabled():
                            next_button = candidate
                            print(f"✅ Found next button with alternative selector: {selector}")
                            break
                    except Exception:
                        continue
            
            # If found, click the next button
            if next_button:
                try:
                    next_button.click()
                    print(f"✅ Clicked next button, navigating to page {current_page_number + 1}")
                    
                    # Wait for page to load
                    print("⏳ Waiting 10 seconds for next page to load...")
                    time.sleep(10)
                    
                    return True
                    
                except Exception as e:
                    print(f"⚠️ Error clicking next button: {e}")
                    return False
            else:
                print("⚠️ Next button not found or not clickable - reached end of results")
                return False
                
        except Exception as e:
            print(f"❌ Error in navigate_to_next_page: {e}")
            return False
    
    def scroll_through_virtual_table(self):
        """Use JavaScript API to trigger virtual scrolling and load all 20 rows"""
        print("📜 Using JavaScript API to trigger virtual scrolling...")
        
        try:
            # Get initial row count
            initial_rows = len(self.driver.find_elements(By.CSS_SELECTOR, 'tr[type="row"]'))
            print(f"📊 Initial visible rows: {initial_rows}")
            
            # Strategy 1: Try to find and interact with the Infragistics grid's JavaScript object
            print("🔄 Attempting to trigger grid data loading via JavaScript...")
            
            try:
                # Look for the grid's JavaScript object and trigger data loading
                grid_script = """
                // Try to find the Infragistics grid object
                var grid = null;
                var result = [];
                
                // Look for common Infragistics grid object names
                var possibleNames = ['ig_Grid', 'igGrid', 'grid', 'dataGrid', 'webGrid', 'G1', 'ctl00'];
                
                for (var i = 0; i < possibleNames.length; i++) {
                    if (window[possibleNames[i]]) {
                        grid = window[possibleNames[i]];
                        result.push('Found grid object: ' + possibleNames[i]);
                        break;
                    }
                }
                
                // If not found in window, try to find in the page
                if (!grid) {
                    var gridElements = document.querySelectorAll('[data-ig*="container"]');
                    if (gridElements.length > 0) {
                        var gridElement = gridElements[0];
                        // Try to get the grid object from the element
                        if (gridElement._ig && gridElement._ig.grid) {
                            grid = gridElement._ig.grid;
                            result.push('Found grid object from element');
                        }
                    }
                }
                
                // Try to find the grid by ID
                if (!grid) {
                    var gridById = document.getElementById('cphNoMargin_cphNoMargin_g_G1');
                    if (gridById) {
                        result.push('Found grid element by ID');
                        // Try to get the grid object from the element
                        if (gridById._ig && gridById._ig.grid) {
                            grid = gridById._ig.grid;
                            result.push('Found grid object from ID element');
                        }
                    }
                }
                
                // Try to find the grid by the control ID
                if (!grid) {
                    var gridByControlId = document.getElementById('ctl00_ctl00_cphNoMargin_cphNoMargin_g_G1_ctl00');
                    if (gridByControlId) {
                        result.push('Found grid control element by ID');
                        // Try to get the grid object from the element
                        if (gridByControlId._ig && gridByControlId._ig.grid) {
                            grid = gridByControlId._ig.grid;
                            result.push('Found grid object from control element');
                        }
                    }
                }
                
                if (grid) {
                    result.push('Grid object found: ' + typeof grid);
                    
                    // Try to trigger data loading
                    if (grid.dataSource && grid.dataSource.load) {
                        result.push('Triggering dataSource.load()');
                        grid.dataSource.load();
                    }
                    
                    if (grid.refresh) {
                        result.push('Triggering grid.refresh()');
                        grid.refresh();
                    }
                    
                    if (grid.dataBind) {
                        result.push('Triggering grid.dataBind()');
                        grid.dataBind();
                    }
                    
                    // Try to set the page size to show all records
                    if (grid.setPageSize) {
                        result.push('Setting page size to 20');
                        grid.setPageSize(20);
                    }
                    
                    // Try to trigger virtual scrolling
                    if (grid.scrollTo) {
                        result.push('Triggering scrollTo(20)');
                        grid.scrollTo(20);
                    }
                    
                    // Try to trigger row loading
                    if (grid.loadRows) {
                        result.push('Triggering loadRows(0, 20)');
                        grid.loadRows(0, 20);
                    }
                    
                    return result.join('; ');
                } else {
                    result.push('Grid object not found');
                    return result.join('; ');
                }
                """
                
                result = self.driver.execute_script(grid_script)
                print(f"📊 JavaScript result: {result}")
                
            except Exception as e:
                print(f"⚠️ JavaScript grid interaction failed: {e}")
            
            # Strategy 2: Try to trigger virtual scrolling by simulating user interactions
            print("🔄 Attempting to trigger virtual scrolling via user simulation...")
            
            try:
                # Find the table container
                table_container = self.driver.find_element(By.CSS_SELECTOR, 'div[data-ig*="container"]')
                
                # Try multiple approaches to trigger virtual scrolling
                scroll_approaches = [
                    # Approach 1: Scroll within the table container
                    lambda: self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", table_container),
                    
                    # Approach 2: Scroll the page down
                    lambda: self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);"),
                    
                    # Approach 3: Use arrow keys to scroll down
                    lambda: self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ARROW_DOWN * 20),
                    
                    # Approach 4: Use Page Down
                    lambda: self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.PAGE_DOWN * 5),
                    
                    # Approach 5: Scroll incrementally within table
                    lambda: self.driver.execute_script("arguments[0].scrollTop += 500;", table_container),
                    
                    # Approach 6: Try to trigger scroll events
                    lambda: self.driver.execute_script("""
                        var container = arguments[0];
                        var events = ['scroll', 'wheel', 'touchmove', 'mousemove'];
                        events.forEach(function(eventType) {
                            var event = new Event(eventType, { bubbles: true, cancelable: true });
                            container.dispatchEvent(event);
                        });
                        container.scrollTop = container.scrollHeight;
                        var resizeEvent = new Event('resize', { bubbles: true, cancelable: true });
                        window.dispatchEvent(resizeEvent);
                        return 'Scroll events triggered';
                    """, table_container),
                    
                    # Approach 7: Try to click on the table to focus it
                    lambda: table_container.click(),
                    
                    # Approach 8: Try to trigger mouse events
                    lambda: self.driver.execute_script("""
                        var container = arguments[0];
                        var rect = container.getBoundingClientRect();
                        var mouseEvent = new MouseEvent('mousemove', {
                            clientX: rect.left + rect.width / 2,
                            clientY: rect.top + rect.height / 2,
                            bubbles: true,
                            cancelable: true
                        });
                        container.dispatchEvent(mouseEvent);
                        return 'Mouse events triggered';
                    """, table_container),
                ]
                
                for approach_idx, approach in enumerate(scroll_approaches):
                    try:
                        print(f"🔄 Trying scroll approach {approach_idx + 1}...")
                        result = approach()
                        print(f"📊 Approach {approach_idx + 1} result: {result}")
                        time.sleep(1)  # Wait for virtual scrolling
                        
                        # Check if we got more rows
                        current_rows = len(self.driver.find_elements(By.CSS_SELECTOR, 'tr[type="row"]'))
                        print(f"📊 After approach {approach_idx + 1}: {current_rows} rows visible")
                        
                        if current_rows >= 20:
                            print("✅ Found all 20 rows!")
                            break
                            
                    except Exception as e:
                        print(f"⚠️ Approach {approach_idx + 1} failed: {e}")
                        continue
                
            except Exception as e:
                print(f"⚠️ Scroll simulation failed: {e}")
            
            # Strategy 3: Try to click on each row sequentially from 1 to 20
            print("🔄 Trying to click on each row sequentially (1-20) to trigger loading...")
            
            try:
                # Keep trying to click on rows until we have 20 rows or no more progress
                max_attempts = 100
                attempt = 0
                last_row_count = 2
                clicked_rows = set()
                
                while attempt < max_attempts and last_row_count < 20:
                    print(f"📊 Attempt {attempt + 1}: Currently have {last_row_count} rows")
                    
                    # Find all visible rows
                    visible_rows = self.driver.find_elements(By.CSS_SELECTOR, 'tr[type="row"]')
                    print(f"📊 Found {len(visible_rows)} visible rows")
                    
                    if len(visible_rows) == 0:
                        print("⚠️ No visible rows found, breaking")
                        break
                    
                    # Try to click on each visible row
                    for row_idx, row in enumerate(visible_rows):
                        try:
                            # Get the count value from the first cell
                            cells = row.find_elements(By.CSS_SELECTOR, 'td')
                            if cells:
                                first_cell = cells[0]
                                count_text = first_cell.text.strip()
                                
                                if count_text and count_text.isdigit():
                                    count_value = int(count_text)
                                    
                                    if count_value not in clicked_rows:
                                        print(f"🔄 Clicking on row {count_value}...")
                                        first_cell.click()
                                        time.sleep(0.8)  # Wait for virtual scrolling to load more data
                                        
                                        # Try to click on other cells in the same row to load more data
                                        try:
                                            # Re-find the row after the first click to avoid stale element reference
                                            current_rows = self.driver.find_elements(By.CSS_SELECTOR, 'tr[type="row"]')
                                            target_row_element = None
                                            
                                            # Find the row with the matching count value
                                            for row in current_rows:
                                                try:
                                                    cells = row.find_elements(By.CSS_SELECTOR, 'td')
                                                    if cells:
                                                        first_cell_text = cells[0].text.strip()
                                                        if first_cell_text == str(count_value):
                                                            target_row_element = row
                                                            break
                                                except:
                                                    continue
                                            
                                            if target_row_element:
                                                other_cells = target_row_element.find_elements(By.CSS_SELECTOR, 'td')
                                                
                                                # Click on each cell in the row to trigger data loading
                                                for cell_idx, cell in enumerate(other_cells):
                                                    try:
                                                        if cell_idx > 0:  # Skip the first cell (count) as we already clicked it
                                                            cell.click()
                                                            time.sleep(0.3)  # Wait between clicks
                                                    except Exception as cell_error:
                                                        print(f"⚠️ Could not click cell {cell_idx} in row {count_value}: {cell_error}")
                                                        continue
                                                        
                                        except Exception as e:
                                            print(f"⚠️ Could not click other cells in row {count_value}: {e}")
                                        
                                        clicked_rows.add(count_value)
                                        
                                        # Check if we got more rows
                                        current_rows = len(self.driver.find_elements(By.CSS_SELECTOR, 'tr[type="row"]'))
                                        print(f"📊 After clicking row {count_value}: {current_rows} rows visible")
                    
                                        if current_rows >= 20:
                                            print("✅ Found all 20 rows!")
                                            break
                                    else:
                                        print(f"🔄 Row {count_value} already clicked, skipping")
                                else:
                                    print(f"⚠️ Could not get count value from row {row_idx + 1}")
                            else:
                                print(f"⚠️ No cells found in row {row_idx + 1}")
                                
                        except Exception as e:
                            print(f"⚠️ Could not click row {row_idx + 1}: {e}")
                            continue
                    
                    # Check if we made progress
                    current_rows = len(self.driver.find_elements(By.CSS_SELECTOR, 'tr[type="row"]'))
                    if current_rows > last_row_count:
                        last_row_count = current_rows
                        print(f"✅ Progress! Now have {current_rows} rows")
                    else:
                        print(f"⚠️ No progress in attempt {attempt + 1}")
                        # Try scrolling a bit to trigger more loading
                        try:
                            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                            time.sleep(0.5)
                        except:
                            pass
                    
                    attempt += 1
                    
                    if current_rows >= 20:
                        break
                        
            except Exception as e:
                print(f"⚠️ Sequential row clicking failed: {e}")
            
            # Strategy 4: Try to find and click on pagination or "Show More" elements
            print("🔄 Looking for pagination or 'Show More' elements...")
            
            try:
                # Look for common pagination elements
                pagination_selectors = [
                    'a[href*="page"]',
                    'button[onclick*="page"]',
                    'input[type="button"][value*="More"]',
                    'input[type="button"][value*="Next"]',
                    'input[type="button"][value*="Show"]',
                    '.pagination a',
                    '.pager a',
                    '[onclick*="loadMore"]',
                    '[onclick*="showMore"]'
                ]
                
                for selector in pagination_selectors:
                    try:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        if elements:
                            print(f"📊 Found {len(elements)} elements with selector: {selector}")
                            for i, element in enumerate(elements):
                                try:
                                    if element.is_displayed() and element.is_enabled():
                                        print(f"🔄 Clicking pagination element {i+1}: {element.text}")
                                        element.click()
                                        time.sleep(1)
                                        
                                        # Check if we got more rows
                                        current_rows = len(self.driver.find_elements(By.CSS_SELECTOR, 'tr[type="row"]'))
                                        print(f"📊 After clicking: {current_rows} rows visible")
                                        
                                        if current_rows >= 20:
                                            print("✅ Found all 20 rows!")
                                            break
                                except Exception as e:
                                    print(f"⚠️ Could not click pagination element {i+1}: {e}")
                                    continue
                    except Exception as e:
                        continue
                        
            except Exception as e:
                print(f"⚠️ Pagination search failed: {e}")
            
            # Check final row count
            final_rows = len(self.driver.find_elements(By.CSS_SELECTOR, 'tr[type="row"]'))
            print(f"🎯 Final row count after JavaScript API attempts: {final_rows}")
            
            if final_rows >= 20:
                print("✅ Successfully loaded all 20 rows!")
            else:
                print(f"⚠️ Only loaded {final_rows} rows out of 20")
            
            return True
            
        except Exception as e:
            print(f"❌ Error during JavaScript API approach: {e}")
            return False


    def extract_search_results_data(self, html: str, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """
        Extract data from the search results table using simple row iteration.
        
        Args:
            html: The HTML string (not used directly in this function, as it operates on the BeautifulSoup object).
            soup: A BeautifulSoup object containing the parsed HTML of the search results page.

        Returns:
            A list of dictionaries, where each dictionary represents a row of extracted data.
        """
        print("🔍 Extracting search results data...")
        
        import json
        
        rows = soup.find_all("tr")
        results = []

        for row_index, row in enumerate(rows, start=1):
            if row_index < 20 or row_index >= 40:
                continue

            cells = row.find_all(["td", "th"])
            if not cells:
                continue

            def cell_text(idx):
                return cells[idx].get_text(strip=True) if len(cells) > idx else ""

            # Build Instrument # & Book-Page from cells 6+7+8
            instrument = f"{cell_text(5)} {cell_text(6)} -{cell_text(7)}"

            data = {
                "Count": cell_text(0),                          # Cell 1
                "Global_Image_Id": cell_text(23),               # Cell 24
                "Image_URL": f"https://meckrod.manatron.com/RealEstate/SearchResults.aspx?global_id={cell_text(23)}&type=img",
                "Instrument # & Book-Page": instrument,         # Cells 6+7+8
                "Date Filed": cell_text(8),                     # Cell 9
                "Document Type": cell_text(9),                  # Cell 10
                "Party Name & Reverse Party Name": cell_text(11),  # Cell 12
                "Legal Description": cell_text(18),             # Cell 19
                "Status": cell_text(19),                        # Cell 20
                "PDF_URL": ""  # Will be populated by PDF extraction
            }

            results.append(data)

        print(json.dumps({"search_results": results}, indent=2))
        print(f"🎯 Successfully extracted {len(results)} records.")
        return results

    def process_pdf_urls_for_page(self, extracted_data: list, page_number: int):
        """Process PDF URLs for all rows on the current page"""
        try:
            print(f"📄 Starting PDF processing for page {page_number} with {len(extracted_data)} records...")
            
            # Check if browser is still alive
            try:
                current_url = self.driver.current_url
                print(f"🔍 Current URL before PDF processing: {current_url}")
            except Exception as e:
                print(f"⚠️ Browser window is closed, cannot process PDFs: {e}")
                return
            
            # Get current page HTML to find rows
            html = self.driver.page_source
            soup = BeautifulSoup(html, 'html.parser')
            rows = soup.find_all("tr")
            # print("+++++++++++++++++++++++++++ Popup Window rows +++++++++++++++++++++++++++")
            # print(rows)
            # print("+++++++++++++++++++++++++++ Popup Window rows +++++++++++++++++++++++++++")
            
            # Find the actual data rows (those with type="row" or containing data)
            data_rows = []
            for row_index, row in enumerate(rows, start=1):
                # Look for rows that contain the paper icon image
                if row.find('img', {'src': '/images/icons/paper.gif'}):
                    data_rows.append((row_index, row))
            
            print(f"📊 Found {len(data_rows)} data rows with paper icons to process for PDF URLs")
            
            # Process each row that has data
            for i, (row_index, row) in enumerate(data_rows):
                if i < len(extracted_data):  # Ensure we have corresponding extracted data
                    record = extracted_data[i]
                    print(f"🔍 Processing PDF for row {row_index} (record {i+1}/{len(extracted_data)})...")
                    
                    # Check if browser is still alive before each PDF extraction
                    try:
                        current_url = self.driver.current_url
                    except Exception as e:
                        print(f"⚠️ Browser window closed during PDF processing: {e}")
                        break
                    
                    # Extract PDF URL for this row
                    pdf_url = self.extract_pdf_url_for_row(row, row_index)
                    record["PDF_URL"] = pdf_url
                    
                    print(f"📄 PDF URL for row {row_index}: {pdf_url}")
            
            print(f"✅ Completed PDF processing for page {page_number}")
            
        except Exception as e:
            print(f"❌ Error processing PDF URLs for page {page_number}: {e}")

    def extract_pdf_url_for_row(self, row, row_index):
        """Extract PDF URL by clicking on the image link for a specific row"""
        try:
            print(f"🔍 Extracting PDF URL for row {row_index}...")
            
            # Debug: Print all cells in this row
            all_cells = row.find_all('td')
            # print(f"🔍 Row {row_index}: Found {len(all_cells)} cells")
            for i, cell in enumerate(all_cells):
                cell_class = cell.get('class', [])
                cell_idx = cell.get('idx', 'N/A')
                cell_type = cell.get('type', 'N/A')
                has_paper_icon = cell.find('img', {'src': '/images/icons/paper.gif'}) is not None
                # print(f"  Cell {i}: class={cell_class}, idx={cell_idx}, type={cell_type}, has_paper_icon={has_paper_icon}")
            
            # Find the image cell - try multiple selectors
            image_cell = None
            selectors = [
                {'class': 'centeredCell', 'idx': '1', 'type': 'cell'},
                {'class': 'centeredCell', 'idx': '1'},
                {'idx': '1', 'type': 'cell'},
                {'idx': '1'},
                {'class': 'centeredCell'}
            ]
            
            for selector in selectors:
                image_cell = row.find('td', selector)
                if image_cell:
                    print(f"✅ Found image cell with selector: {selector}")
                    break
            
            if not image_cell:
                print(f"⚠️ Row {row_index}: Image cell not found with any selector")
                return ""
            
            # Find the clickable div with the image
            static_link_div = image_cell.find('div', class_='staticLink')
            if not static_link_div:
                print(f"⚠️ Row {row_index}: Static link div not found")
                return ""
            
            # Find the image element
            img_element = static_link_div.find('img', {'src': '/images/icons/paper.gif'})
            if not img_element:
                print(f"⚠️ Row {row_index}: Paper icon image not found")
                return ""
            
            # Click on the image/div to open the popup
            try:
                print(f"🖱️ Clicking on paper icon image for row {row_index}...")
                
                # Check if browser is still alive
                try:
                    current_url = self.driver.current_url
                    print(f"🔍 Current URL before click: {current_url}")
                except Exception as e:
                    print(f"⚠️ Browser window is closed: {e}")
                    return ""
                
                # Use Selenium to find and click the element - NEW TAB APPROACH
                try:
                    # Find the element using Selenium by looking for the paper icon
                    paper_icon_element = self.driver.find_element(By.CSS_SELECTOR, 'img[src="/images/icons/paper.gif"]')
                    if paper_icon_element and paper_icon_element.is_displayed():
                        print(f"✅ Found paper icon element, opening in new tab...")
                        # Use Ctrl+Click to open in new tab
                        from selenium.webdriver.common.keys import Keys
                        from selenium.webdriver.common.action_chains import ActionChains
                        
                        actions = ActionChains(self.driver)
                        actions.key_down(Keys.CONTROL).click(paper_icon_element).key_up(Keys.CONTROL).perform()
                        print(f"✅ Opened image link in new tab")
                    else:
                        # Try clicking the parent div
                        static_link_element = self.driver.find_element(By.CSS_SELECTOR, 'div.staticLink')
                        if static_link_element and static_link_element.is_displayed():
                            print(f"✅ Found static link element, opening in new tab...")
                            # Use Ctrl+Click to open in new tab
                            from selenium.webdriver.common.keys import Keys
                            from selenium.webdriver.common.action_chains import ActionChains
                            
                            actions = ActionChains(self.driver)
                            actions.key_down(Keys.CONTROL).click(static_link_element).key_up(Keys.CONTROL).perform()
                            print(f"✅ Opened image link in new tab")
                        else:
                            print(f"⚠️ No clickable element found")
                            return ""
                        
                except Exception as selenium_error:
                    print(f"⚠️ Selenium click failed: {selenium_error}")
                    return ""
                
                time.sleep(3)  # Wait for new tab to open
                
                # Switch to the new tab
                try:
                    original_window = self.driver.current_window_handle
                    all_windows = self.driver.window_handles
                    
                    if len(all_windows) > 1:
                        # Switch to the new tab
                        new_tab = [w for w in all_windows if w != original_window][0]
                        self.driver.switch_to.window(new_tab)
                        print(f"✅ Switched to new tab for row {row_index}")
                        
                        # Wait for page to load
                        print(f"⏳ Waiting 10 seconds for page to load...")
                        time.sleep(10)
                        
                        # Get HTML content and soup of the new tab
                        print(f"🔍 Getting HTML content of new tab for row {row_index}...")
                        new_tab_html = self.driver.page_source
                        new_tab_soup = BeautifulSoup(new_tab_html, 'html.parser')
                        
                        # Print debugging information about the new tab
                        print(f"🔍 New tab HTML length: {len(new_tab_html)} characters")
                        print(f"🔍 New tab title: {self.driver.title}")
                        print(f"🔍 New tab URL: {self.driver.current_url}")
                        
                        # # Print first 1000 characters of the new tab HTML
                        # print(f"🔍 First 1000 characters of new tab HTML:")
                        # print(new_tab_html[:1000])
                        # print("=" * 50)
                        
                        # Look for specific elements in the new tab
                        print(f"🔍 Looking for specific elements in new tab...")
                        
                        # Check for pnlSidebar
                        pnl_sidebar = new_tab_soup.find('div', {'id': 'pnlSidebar'})
                        if pnl_sidebar:
                            print("✅ Found pnlSidebar div in new tab!")
                        else:
                            print("⚠️ pnlSidebar div not found in new tab")
                        
                        # Check for pnlPrintNow
                        pnl_print_now = new_tab_soup.find('div', {'id': 'pnlPrintNow'})
                        if pnl_print_now:
                            print("✅ Found pnlPrintNow div in new tab!")
                        else:
                            print("⚠️ pnlPrintNow div not found in new tab")
                        
                        # Check for buttons/inputs
                        buttons = new_tab_soup.find_all(['button', 'input'])
                        print(f"🔍 Found {len(buttons)} buttons/inputs in new tab:")
                        for i, btn in enumerate(buttons[:5]):  # Show first 5
                            btn_type = btn.get('type', 'N/A')
                            btn_id = btn.get('id', 'N/A')
                            btn_value = btn.get('value', 'N/A')
                            btn_text = btn.get_text(strip=True)[:50]  # First 50 chars
                            print(f"  Button {i}: type={btn_type}, id={btn_id}, value={btn_value}, text='{btn_text}'")
                        
                        # Look for the print button/div
                        pdf_url = self.find_and_click_print_button(row_index, new_tab_soup)
                        
                        # Close the new tab
                        try:
                            self.driver.close()
                            print(f"✅ Closed new tab")
                        except Exception as e:
                            print(f"⚠️ Error closing new tab: {e}")
                        
                        # Switch back to original window
                        try:
                            self.driver.switch_to.window(original_window)
                            print(f"✅ Switched back to original window")
                        except Exception as e:
                            print(f"⚠️ Error switching back to original window: {e}")
                            # Try to get the first available window
                            try:
                                all_windows = self.driver.window_handles
                                if all_windows:
                                    self.driver.switch_to.window(all_windows[0])
                                    print(f"✅ Switched to first available window")
                            except Exception as e2:
                                print(f"⚠️ Could not switch to any window: {e2}")
                                return ""
                        
                        return pdf_url
                    else:
                        print(f"⚠️ Row {row_index}: New tab did not open")
                        return ""
                except Exception as e:
                    print(f"⚠️ Row {row_index}: Error handling new tab: {e}")
                    return ""
                    
            except Exception as e:
                print(f"⚠️ Row {row_index}: Error clicking image: {e}")
                return ""
                
        except Exception as e:
            print(f"⚠️ Row {row_index}: Error in PDF extraction: {e}")
            return ""

    def find_and_click_get_image_button(self, row_index):
        """Find and click the 'Get Image Now' button using multiple strategies"""
        try:
            print(f"🔍 Searching for 'Get Image' button for row {row_index}...")
            
            # Strategy 1: Target the specific Infragistics button structure
            print("🔄 Strategy 1: Targeting Infragistics button structure...")
            infragistics_selectors = [
                # Target the actual hidden input button by ID
                'input#btnProcessNow[type="button"][value="Get Image Now"]',
                'input[id="btnProcessNow"]',
                # Target by the table structure
                'table#btnProcessNow__2 input#btnProcessNow',
                'table#btnProcessNow__1 input#btnProcessNow', 
                'td#btnProcessNow__5 input#btnProcessNow',
                # Target by the pnlPrintNow container
                'div#pnlPrintNow input#btnProcessNow',
                'div#pnlPrintNow input[type="button"]',
                # Target by accesskey
                'input[accesskey="N"]',
                'input[accesskey="N"][value="Get Image Now"]'
            ]
            
            for selector in infragistics_selectors:
                try:
                    print(f"   🔍 Trying Infragistics selector: {selector}")
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        print(f"   ✅ Found {len(elements)} elements with selector: {selector}")
                        for element in elements:
                            try:
                                # For Infragistics buttons, we might need to click even if not visually displayed
                                is_enabled = element.is_enabled()
                                element_id = element.get_attribute('id')
                                element_value = element.get_attribute('value')
                                
                                print(f"   🔍 Element: id={element_id}, value='{element_value}', enabled={is_enabled}")
                                
                                if is_enabled and element_id == 'btnProcessNow':
                                    print(f"   🖱️ Clicking Infragistics button: {element_value}")
                                    
                                    # Try regular click first
                                    try:
                                        element.click()
                                        print(f"   ✅ Regular click successful!")
                                    except Exception as e:
                                        print(f"   ⚠️ Regular click failed: {e}, trying JavaScript...")
                                        # Fallback to JavaScript click for hidden elements
                                        self.driver.execute_script("arguments[0].click();", element)
                                        print(f"   ✅ JavaScript click successful!")
                                    
                                    # Wait for response
                                    print(f"   ⏳ Waiting 40 seconds for page to load...")
                                    time.sleep(40)
                                    
                                    final_url = self.driver.current_url
                                    print(f"   📄 Final URL after click: {final_url}")
                                    return final_url
                            except Exception as e:
                                print(f"   ⚠️ Could not click element: {e}")
                                continue
                except Exception as e:
                    print(f"   ⚠️ Selector '{selector}' failed: {e}")
                    continue
            
            # Strategy 2: Look for buttons by text content using XPath
            print("🔄 Strategy 2: Searching by text content...")
            text_patterns = [
                "Get Image Now",
                "Get Image New", 
                "Get Image",
                "Process Now",
                "Download",
                "View"
            ]
            
            for pattern in text_patterns:
                try:
                    print(f"   🔍 Looking for text: '{pattern}'")
                    
                    # Enhanced XPath selectors including Infragistics structure
                    xpath_selectors = [
                        f"//input[@type='button'][@value='{pattern}']",
                        f"//input[@type='submit'][@value='{pattern}']",
                        f"//button[contains(text(), '{pattern}')]",
                        f"//input[contains(@value, '{pattern}')]",
                        # Specific Infragistics patterns
                        f"//span[contains(text(), '{pattern}')]/following-sibling::input[@type='button']",
                        f"//span[contains(text(), '{pattern}')]/parent::td//input[@type='button']",
                        f"//td[contains(.//span/text(), '{pattern}')]//input[@type='button']",
                        f"//table[@id='btnProcessNow__2']//input[@value='{pattern}']",
                        f"//div[@id='pnlPrintNow']//input[@value='{pattern}']",
                        f"//*[contains(text(), '{pattern}')]//input[@type='button']",
                        f"//*[contains(text(), '{pattern}')]//input[@type='submit']",
                        f"//td[contains(text(), '{pattern}')]//input",
                        f"//span[contains(text(), '{pattern}')]//input"
                    ]
                    
                    for xpath in xpath_selectors:
                        try:
                            elements = self.driver.find_elements(By.XPATH, xpath)
                            if elements:
                                print(f"   ✅ Found {len(elements)} elements with XPath: {xpath}")
                                for element in elements:
                                    try:
                                        # For Infragistics, check if enabled rather than displayed
                                        if element.is_enabled():
                                            print(f"   🖱️ Clicking element: {element.tag_name} with text/value: '{element.get_attribute('value') or element.text}'")
                                            
                                            try:
                                                element.click()
                                                print(f"   ✅ Regular click successful!")
                                            except Exception as e:
                                                print(f"   ⚠️ Regular click failed: {e}, trying JavaScript...")
                                                self.driver.execute_script("arguments[0].click();", element)
                                                print(f"   ✅ JavaScript click successful!")
                                            
                                            # Wait for response
                                            print(f"   ⏳ Waiting 40 seconds for page to load...")
                                            time.sleep(40)
                                            
                                            final_url = self.driver.current_url
                                            print(f"   📄 Final URL after click: {final_url}")
                                            return final_url
                                    except Exception as e:
                                        print(f"   ⚠️ Could not click element: {e}")
                                        continue
                        except Exception as e:
                            continue
                except Exception as e:
                    print(f"   ⚠️ Pattern '{pattern}' search failed: {e}")
                    continue
            
            # Strategy 3: Look for buttons by ID patterns
            print("🔄 Strategy 3: Searching by ID patterns...")
            id_patterns = [
                "btnProcessNow",
                "btnProcess", 
                "btnDownload",
                "btnGetImage",
                "btnView"
            ]
            
            for id_pattern in id_patterns:
                try:
                    print(f"   🔍 Looking for ID containing: '{id_pattern}'")
                    elements = self.driver.find_elements(By.CSS_SELECTOR, f"input[id*='{id_pattern}'], button[id*='{id_pattern}']")
                    if elements:
                        print(f"   ✅ Found {len(elements)} elements with ID pattern: {id_pattern}")
                        for element in elements:
                            try:
                                if element.is_displayed() and element.is_enabled():
                                    print(f"   🖱️ Clicking element with ID: {element.get_attribute('id')}")
                                    element.click()
                                    print(f"   ✅ Successfully clicked!")
                                    
                                    # Wait 5 seconds as requested
                                    print(f"   ⏳ Waiting 30 seconds for page to load...")
                                    time.sleep(30)
                                    
                                    # Get final URL and look for PDF content
                                    final_url = self.driver.current_url
                                    print(f"   📄 Final URL after click: {final_url}")
                                    
                                    # Check if we've been redirected to a PDF delivery page
                                    pdf_url = self.extract_pdf_download_url()
                                    if pdf_url:
                                        print(f"   🎯 Found PDF download URL: {pdf_url}")
                                        return pdf_url
                                    else:
                                        print(f"   ⚠️ No PDF download URL found, returning page URL: {final_url}")
                                        return final_url
                            except Exception as e:
                                print(f"   ⚠️ Could not click element: {e}")
                                continue
                except Exception as e:
                    print(f"   ⚠️ ID pattern '{id_pattern}' search failed: {e}")
                    continue
            
            # Strategy 4: Look for any clickable element in tables
            print("🔄 Strategy 4: Searching in table structures...")
            try:
                tables = self.driver.find_elements(By.TAG_NAME, "table")
                print(f"   🔍 Found {len(tables)} tables to search...")
                
                for i, table in enumerate(tables):
                    print(f"   🔍 Searching table {i+1}...")
                    buttons_in_table = table.find_elements(By.CSS_SELECTOR, "input[type='button'], input[type='submit'], button")
                    
                    if buttons_in_table:
                        print(f"   ✅ Found {len(buttons_in_table)} buttons in table {i+1}")
                        for j, button in enumerate(buttons_in_table):
                            try:
                                if button.is_displayed() and button.is_enabled():
                                    value = button.get_attribute('value') or button.text or "Unknown"
                                    print(f"      🖱️ Trying to click button {j+1} in table {i+1}: '{value}'")
                                    button.click()
                                    print(f"      ✅ Successfully clicked!")
                                    
                                    # Wait 5 seconds as requested
                                    print(f"      ⏳ Waiting 40 seconds for page to load...")
                                    time.sleep(40)
                                    
                                    # Get final URL
                                    final_url = self.driver.current_url
                                    print(f"      📄 Final URL after click: {final_url}")
                                    return final_url
                            except Exception as e:
                                print(f"      ⚠️ Could not click button {j+1}: {e}")
                                continue
            except Exception as e:
                print(f"   ⚠️ Table search failed: {e}")
            
            # Strategy 5: Enhanced JavaScript approach for Infragistics buttons
            print("🔄 Strategy 5: Enhanced JavaScript approach for Infragistics...")
            js_scripts = [
                # Target the specific Infragistics btnProcessNow button
                "var btn = document.getElementById('btnProcessNow'); if(btn) { btn.click(); return 'Clicked btnProcessNow by ID'; }",
                
                # Target by the Infragistics table structure
                "var table = document.getElementById('btnProcessNow__2'); if(table) { var btn = table.querySelector('input#btnProcessNow'); if(btn) { btn.click(); return 'Clicked via btnProcessNow__2 table'; } }",
                "var table = document.getElementById('btnProcessNow__1'); if(table) { var btn = table.querySelector('input#btnProcessNow'); if(btn) { btn.click(); return 'Clicked via btnProcessNow__1 table'; } }",
                
                # Target by the cell containing the button
                "var cell = document.getElementById('btnProcessNow__5'); if(cell) { var btn = cell.querySelector('input#btnProcessNow'); if(btn) { btn.click(); return 'Clicked via btnProcessNow__5 cell'; } }",
                
                # Target by the pnlPrintNow div
                "var div = document.getElementById('pnlPrintNow'); if(div) { var btn = div.querySelector('input#btnProcessNow'); if(btn) { btn.click(); return 'Clicked via pnlPrintNow div'; } }",
                
                # Target by accesskey
                "var btn = document.querySelector('input[accesskey=\"N\"]'); if(btn) { btn.click(); return 'Clicked button with accesskey N'; }",
                
                # Target by value attribute
                "var btn = document.querySelector('input[value=\"Get Image Now\"]'); if(btn) { btn.click(); return 'Clicked Get Image Now button'; }",
                
                # Alternative approaches for Infragistics
                "var btns = document.querySelectorAll('input[type=\"button\"][id*=\"btnProcessNow\"]'); for(var i=0; i<btns.length; i++) { if(btns[i]) { btns[i].click(); return 'Clicked btnProcessNow variation ' + i; } }",
                
                # Trigger click on the visible span (sometimes works with Infragistics)
                "var span = document.getElementById('btnProcessNow__3'); if(span && span.textContent.includes('Get Image')) { span.click(); return 'Clicked visible span'; }",
                
                # Generic fallbacks
                "var btn = document.querySelector('input[value*=\"Get Image\"]'); if(btn) { btn.click(); return 'Clicked Get Image button'; }",
                "var btn = document.querySelector('input[type=\"button\"]'); if(btn) { btn.click(); return 'Clicked first button'; }",
                "var btn = document.querySelector('input[type=\"submit\"]'); if(btn) { btn.click(); return 'Clicked first submit'; }",
                "var btns = document.querySelectorAll('input[type=\"button\"], input[type=\"submit\"], button'); for(var i=0; i<btns.length; i++) { if(btns[i].offsetParent !== null) { btns[i].click(); return 'Clicked visible button ' + i; } }"
            ]
            
            for i, script in enumerate(js_scripts):
                try:
                    print(f"   🔍 JavaScript approach {i+1}...")
                    result = self.driver.execute_script(script)
                    if result:
                        print(f"   ✅ JavaScript result: {result}")
                        
                        # Wait 5 seconds as requested
                        print(f"   ⏳ Waiting 40 seconds for page to load...")
                        time.sleep(40)
                        
                        # Get final URL
                        final_url = self.driver.current_url
                        print(f"   📄 Final URL after JavaScript click: {final_url}")
                        return final_url
                except Exception as e:
                    print(f"   ⚠️ JavaScript approach {i+1} failed: {e}")
                    continue
            
            # Strategy 6: Last resort - click any visible, enabled button
            print("🔄 Strategy 6: Last resort - clicking first visible button...")
            try:
                all_buttons = self.driver.find_elements(By.CSS_SELECTOR, "input[type='button'], input[type='submit'], button")
                print(f"   🔍 Found {len(all_buttons)} total buttons on page")
                
                for i, button in enumerate(all_buttons):
                    try:
                        if button.is_displayed() and button.is_enabled():
                            value = button.get_attribute('value') or button.text or button.get_attribute('id') or "Unknown"
                            print(f"   🖱️ Last resort: clicking button {i+1}: '{value}'")
                            button.click()
                            print(f"   ✅ Successfully clicked!")
                            
                            # Wait 5 seconds as requested
                            print(f"   ⏳ Waiting 40 seconds for page to load...")
                            time.sleep(40)
                            
                            # Get final URL and look for PDF content
                            final_url = self.driver.current_url
                            print(f"   📄 Final URL after click: {final_url}")
                            
                            # Check if we've been redirected to a PDF delivery page
                            pdf_url = self.extract_pdf_download_url()
                            if pdf_url:
                                print(f"   🎯 Found PDF download URL: {pdf_url}")
                                return pdf_url
                            else:
                                print(f"   ⚠️ No PDF download URL found, returning page URL: {final_url}")
                                return final_url
                    except Exception as e:
                        print(f"   ⚠️ Could not click button {i+1}: {e}")
                        continue
            except Exception as e:
                print(f"   ⚠️ Last resort strategy failed: {e}")
            
            print(f"❌ All strategies failed - could not find any clickable button for row {row_index}")
            return ""
            
        except Exception as e:
            print(f"❌ Error in find_and_click_get_image_button for row {row_index}: {e}")
            return ""

    def find_and_click_get_image_button_in_iframe(self, row_index, retry_count=0, max_retries=3):
        """Find and click the 'Get Image Now' button inside an iframe with retry mechanism"""
        import time
        try:
            print(f"🔍 Searching for 'Get Image' button inside iframe for {row_index} (attempt {retry_count + 1}/{max_retries + 1})...")
            
            # Enable network logging to capture PDF URL from requests
            print(f"🔍 Enabling network request monitoring...")
            self.driver.execute_cdp_cmd('Network.enable', {})
            
            # First, analyze what buttons are available in the iframe
            all_inputs = self.driver.find_elements(By.CSS_SELECTOR, "input")
            all_buttons = self.driver.find_elements(By.CSS_SELECTOR, "button")
            
            print(f"📊 Iframe contains {len(all_inputs)} inputs and {len(all_buttons)} buttons")
            
            # List all buttons for debugging
            for i, inp in enumerate(all_inputs[:10]):  # Show first 10
                try:
                    inp_type = inp.get_attribute('type')
                    inp_id = inp.get_attribute('id') or 'No ID'
                    inp_value = inp.get_attribute('value') or 'No value'
                    inp_name = inp.get_attribute('name') or 'No name'
                    is_displayed = inp.is_displayed()
                    is_enabled = inp.is_enabled()
                    
                    print(f"   Input {i+1}: type={inp_type}, id={inp_id}, value='{inp_value}', name={inp_name}, visible={is_displayed}, enabled={is_enabled}")
                    
                    # Check if this looks like our target button
                    if any(text in inp_value.lower() for text in ['get image', 'process', 'download']) and is_displayed and is_enabled:
                        print(f"   🎯 Found potential target button: Input {i+1}")
                except Exception as e:
                    print(f"   ⚠️ Error analyzing input {i+1}: {e}")
                    continue
            
            # Strategy 1: Target exact Infragistics button structure from user's HTML
            print(f"🔄 Strategy 1: Targeting exact Infragistics button structure...")
            infragistics_selectors = [
                # Exact structure from user's HTML - most specific first
                'div#pnlPrintNow table#btnProcessNow__2 table#btnProcessNow__1 td#btnProcessNow__5 input#btnProcessNow[type="button"][value="Get Image Now"][accesskey="N"]',
                'div#pnlPrintNow input#btnProcessNow[type="button"][value="Get Image Now"][accesskey="N"]',
                'table#btnProcessNow__2 input#btnProcessNow[type="button"][value="Get Image Now"]',
                'td#btnProcessNow__5 input#btnProcessNow[accesskey="N"]',
                # Progressive fallbacks
                'input#btnProcessNow[type="button"][value="Get Image Now"]',
                'input#btnProcessNow[accesskey="N"]',
                'input[id="btnProcessNow"]',
                # Infragistics attribute targeting from user's HTML
                'input[ig_b="btnProcessNow"][type="button"]',
                'table[ig_b="btnProcessNow"] input#btnProcessNow',
                'td[ig_b="btnProcessNow"] input[type="button"]',
                'div#pnlPrintNow input[ig_b="btnProcessNow"]',
                # Additional fallbacks
                'table#btnProcessNow__2 input#btnProcessNow',
                'table#btnProcessNow__1 input#btnProcessNow', 
                'td#btnProcessNow__5 input#btnProcessNow',
                'div#pnlPrintNow input#btnProcessNow',
                'div#pnlPrintNow input[type="button"]',
                'input[accesskey="N"][value="Get Image Now"]'
            ]
            
            for selector in infragistics_selectors:
                try:
                    print(f"   🔍 Trying Infragistics selector: {selector}")
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        print(f"   ✅ Found {len(elements)} elements with selector: {selector}")
                        for element in elements:
                            try:
                                is_enabled = element.is_enabled()
                                element_id = element.get_attribute('id')
                                element_value = element.get_attribute('value')
                                
                                print(f"   🔍 Element: id={element_id}, value='{element_value}', enabled={is_enabled}")
                                
                                if is_enabled and element_id == 'btnProcessNow':
                                    print(f"   🖱️ Clicking Infragistics button: {element_value}")
                                    
                                    # Store initial window count
                                    initial_windows = self.driver.window_handles
                                    initial_window_count = len(initial_windows)
                                    current_window = self.driver.current_window_handle
                                    
                                    # Clear network logs and click button
                                    print(f"   🔍 Clearing network logs and clicking button...")
                                    self.driver.execute_cdp_cmd('Network.clearBrowserCache', {})
                                    
                                    # Click the button and capture PDF URL directly (no recursion)
                                    print(f"   🖱️ Clicking button and capturing PDF URL...")
                                    try:
                                        element.click()
                                        print(f"   ✅ Button click successful!")
                                    except Exception as e:
                                        print(f"   ⚠️ Regular click failed: {e}, trying JavaScript...")
                                        self.driver.execute_script("arguments[0].click();", element)
                                        print(f"   ✅ JavaScript click successful!")
                                    
                                    # Capture PDF URL using CDP interceptors
                                    pdf_url = self.capture_pdf_url_with_cdp_interceptors(15)
                                    
                                    if pdf_url:
                                        print(f"   🎉 Successfully captured PDF URL: {pdf_url}")
                                        return pdf_url
                                    else:
                                        print(f"   ⚠️ No PDF URL captured, will retry if attempts remaining...")
                                    
                                        # FALLBACK: Single PDF extraction
                                        print(f"   🚀 Fallback: Single PDF extraction with CDP...")
                                        try:
                                            element.click()
                                            print(f"   ✅ Regular click successful!")
                                        except Exception as e:
                                            print(f"   ⚠️ Regular click failed: {e}, trying JavaScript...")
                                            self.driver.execute_script("arguments[0].click();", element)
                                            print(f"   ✅ JavaScript click successful!")
                                        
                                        pdf_url_from_cdp = self.capture_pdf_url_with_cdp_interceptors(20)
                                        
                                        if pdf_url_from_cdp:
                                            print(f"   🎉 Found session URL from CDP: {pdf_url_from_cdp}")
                                            
                                            # Try to download and verify the PDF
                                            pdf_path = self.download_pdf_direct(pdf_url_from_cdp, f"{row_index}_cdp")
                                            if pdf_path:
                                                print(f"   🎉 Successfully downloaded PDF with CDP: {pdf_path}")
                                                return pdf_url_from_cdp
                                        
                                        # Continue with other fallbacks...
                                        print(f"   🔄 Continuing with additional fallback strategies...")
                                        break  # Exit this strategy and try the next ones
                            except Exception as e:
                                print(f"   ⚠️ Could not process element: {e}")
                                continue
                except Exception as e:
                    print(f"   ⚠️ Selector '{selector}' failed: {e}")
                    continue
            
            # Strategy 2: Look for buttons with "Get Image" in value
            target_patterns = ['Get Image Now', 'Get Image', 'Process Now', 'Download']
            
            for pattern in target_patterns:
                print(f"🔄 Looking for buttons with pattern: '{pattern}'")
                
                # Try input elements with enhanced XPath for Infragistics
                xpath_selectors = [
                    f"//input[contains(@value, '{pattern}')]",
                    f"//input[@type='button'][contains(@value, '{pattern}')]",
                    # Specific Infragistics patterns
                    f"//div[@id='pnlPrintNow']//input[@value='{pattern}']",
                    f"//table[@id='btnProcessNow__2']//input[@value='{pattern}']",
                    f"//td[@id='btnProcessNow__5']//input[@value='{pattern}']",
                    f"//span[contains(text(), '{pattern}')]/following-sibling::input[@type='button']",
                    f"//span[contains(text(), '{pattern}')]/parent::td//input[@type='button']"
                ]
                
                for xpath in xpath_selectors:
                    try:
                        inputs = self.driver.find_elements(By.XPATH, xpath)
                        if inputs:
                            print(f"   ✅ Found {len(inputs)} input elements with '{pattern}' using XPath: {xpath}")
                            for inp in inputs:
                                try:
                                    # For Infragistics, check if enabled rather than displayed
                                    if inp.is_enabled():
                                        print(f"   🖱️ Clicking input with value: '{inp.get_attribute('value')}'")
                                        
                                        # Store initial window count
                                        initial_windows = self.driver.window_handles
                                        initial_window_count = len(initial_windows)
                                        current_window = self.driver.current_window_handle
                                        
                                        # Clear network logs and click button
                                        print(f"   🔍 Clearing network logs and clicking button...")
                                        self.driver.execute_cdp_cmd('Network.clearBrowserCache', {})
                                        
                                        # ENHANCED STRATEGY: Multi-PDF extraction from dropdown
                                        print(f"   🚀 Starting multi-PDF extraction workflow...")
                                        pdf_urls_downloaded = self.extract_multiple_pdfs_from_popup(row_index, inp)
                                        
                                        if pdf_urls_downloaded:
                                            print(f"   🎉 Successfully downloaded {len(pdf_urls_downloaded)} PDFs from popup!")
                                            return pdf_urls_downloaded[0]  # Return the first URL for compatibility
                                        else:
                                            print(f"   ⚠️ Multi-PDF extraction failed, trying single CDP strategy as fallback...")
                                        
                                            # FALLBACK: Single PDF extraction
                                            print(f"   🚀 Fallback: Single PDF extraction with CDP...")
                                            try:
                                                inp.click()  # Click the button for single extraction
                                                print(f"   ✅ Regular click successful!")
                                            except Exception as e:
                                                print(f"   ⚠️ Regular click failed: {e}, trying JavaScript...")
                                                self.driver.execute_script("arguments[0].click();", inp)
                                                print(f"   ✅ JavaScript click successful!")
                                            
                                            pdf_url_from_cdp = self.capture_pdf_url_with_cdp_interceptors(20)
                                            
                                            if pdf_url_from_cdp:
                                                print(f"   🎉 Found session URL from CDP: {pdf_url_from_cdp}")
                                                
                                                # Try to download and verify the PDF
                                                pdf_path = self.download_pdf_direct(pdf_url_from_cdp, f"{row_index}_cdp")
                                                if pdf_path:
                                                    print(f"   🎉 Successfully downloaded PDF with CDP: {pdf_path}")
                                                    return pdf_url_from_cdp
                                                else:
                                                    print(f"   ⚠️ CDP PDF download failed, trying popup strategy as fallback...")
                                        
                                        # FALLBACK STRATEGY: Popup-and-capture if CDP fails
                                        print(f"   🔄 Fallback: Using popup-and-capture strategy...")
                                        pdf_url_from_popup = self.capture_pdf_url_from_popup_history(row_index)
                                        
                                        if pdf_url_from_popup:
                                            print(f"   🎉 Found PDF URL from popup history: {pdf_url_from_popup}")
                                            
                                            # Try to download and verify the PDF
                                            pdf_path = self.download_pdf_direct(pdf_url_from_popup, row_index)
                                            if pdf_path:
                                                print(f"   🎉 Successfully downloaded PDF: {pdf_path}")
                                                return pdf_url_from_popup
                                            else:
                                                print(f"   ⚠️ Popup PDF download failed, trying network monitoring as fallback...")
                                                
                                                # FALLBACK: Try network monitoring if popup strategy fails
                                                print(f"   📡 Fallback: Monitoring network requests...")
                                                pdf_url_from_network = self.capture_pdf_url_from_network_requests(15)
                                                
                                                if pdf_url_from_network:
                                                    print(f"   🎯 Found PDF URL from network monitoring: {pdf_url_from_network}")
                                                    fallback_path = self.download_pdf_direct(pdf_url_from_network, f"{row_index}_network")
                                                    if fallback_path:
                                                        print(f"   🎉 Network fallback successful: {fallback_path}")
                                                        return pdf_url_from_network
                                        else:
                                            print(f"   ⚠️ Popup strategy failed, trying network monitoring...")
                                            
                                            # FALLBACK: Network monitoring if popup capture fails
                                            print(f"   📡 Fallback: Monitoring network requests...")
                                            pdf_url_from_network = self.capture_pdf_url_from_network_requests(15)
                                            
                                            if pdf_url_from_network:
                                                print(f"   🎯 Found PDF URL from network monitoring: {pdf_url_from_network}")
                                                fallback_path = self.download_pdf_direct(pdf_url_from_network, f"{row_index}_network")
                                                if fallback_path:
                                                    print(f"   🎉 Network fallback successful: {fallback_path}")
                                                    return pdf_url_from_network
                                        
                                        # If we get here, all extraction methods failed for this element
                                        print(f"   ⚠️ All extraction methods failed for this element, trying next...")
                                        
                                except Exception as e:
                                    print(f"   ⚠️ Could not click input: {e}")
                                    continue
                    except Exception as e:
                        print(f"   ⚠️ XPath selector failed: {e}")
                        continue
            
            # Strategy 3: Look for button by ID patterns
            id_patterns = ['btnProcessNow', 'btnGetImage', 'btnDownload']
            
            for pattern in id_patterns:
                print(f"🔄 Looking for buttons with ID pattern: '{pattern}'")
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, f"input[id*='{pattern}'], button[id*='{pattern}']")
                    if elements:
                        print(f"   ✅ Found {len(elements)} elements with ID pattern '{pattern}'")
                        for elem in elements:
                            try:
                                if elem.is_displayed() and elem.is_enabled():
                                    elem_id = elem.get_attribute('id')
                                    elem_value = elem.get_attribute('value') or elem.text
                                    print(f"   🖱️ Clicking element with ID: {elem_id}, value: '{elem_value}'")
                                    elem.click()
                                    
                                    # Wait 5 seconds as requested
                                    print(f"   ⏳ Waiting 30 seconds for page to load...")
                                    time.sleep(30)
                                    
                                    # Get final URL and look for PDF content
                                    final_url = self.driver.current_url
                                    print(f"   📄 Final URL after click: {final_url}")
                                    
                                    # Check if we've been redirected to a PDF delivery page
                                    pdf_url = self.extract_pdf_download_url()
                                    if pdf_url:
                                        print(f"   🎯 Found PDF download URL: {pdf_url}")
                                        return pdf_url
                                    else:
                                        print(f"   ⚠️ No PDF download URL found, returning page URL: {final_url}")
                                        return final_url
                            except Exception as e:
                                print(f"   ⚠️ Could not click element: {e}")
                                continue
                except Exception as e:
                    print(f"   ⚠️ ID pattern search failed: {e}")
                    continue
            
            # Strategy 4: Try to click the first visible, enabled button
            print(f"🔄 Last resort: clicking first visible button in iframe...")
            try:
                all_clickable = self.driver.find_elements(By.CSS_SELECTOR, "input[type='button'], input[type='submit'], button")
                print(f"   📊 Found {len(all_clickable)} potentially clickable elements")
                
                for i, elem in enumerate(all_clickable):
                    try:
                        if elem.is_displayed() and elem.is_enabled():
                            elem_type = elem.get_attribute('type')
                            elem_id = elem.get_attribute('id') or 'No ID'
                            elem_value = elem.get_attribute('value') or elem.text or 'No value'
                            
                            print(f"   🖱️ Trying to click element {i+1}: type={elem_type}, id={elem_id}, value='{elem_value}'")
                            elem.click()
                            
                            # Wait 5 seconds as requested
                            print(f"   ⏳ Waiting 30 seconds for page to load...")
                            time.sleep(30)
                            
                            # Get final URL and look for PDF content
                            final_url = self.driver.current_url
                            print(f"   📄 Final URL after click: {final_url}")
                            
                            # Check if we've been redirected to a PDF delivery page
                            pdf_url = self.extract_pdf_download_url()
                            if pdf_url:
                                print(f"   🎯 Found PDF download URL: {pdf_url}")
                                return pdf_url
                            else:
                                print(f"   ⚠️ No PDF download URL found, returning page URL: {final_url}")
                                return final_url
                            
                    except Exception as e:
                        print(f"   ⚠️ Could not click element {i+1}: {e}")
                        continue
            except Exception as e:
                print(f"   ⚠️ Last resort strategy failed: {e}")
            
            print(f"❌ Could not find any clickable button in iframe for {row_index}")
            
            # Retry logic - attempt again if we haven't exceeded max retries
            if retry_count < max_retries:
                print(f"🔄 Retrying button finding for {row_index} (attempt {retry_count + 2}/{max_retries + 1})...")
                time.sleep(2)  # Wait before retry
                return self.find_and_click_get_image_button_in_iframe(row_index, retry_count + 1, max_retries)
            else:
                print(f"❌ All {max_retries + 1} attempts failed for {row_index}, proceeding to next PDF")
                return ""
            
        except Exception as e:
            print(f"❌ Error in find_and_click_get_image_button_in_iframe for {row_index}: {e}")
            
            # Retry logic for exceptions too
            if retry_count < max_retries:
                print(f"🔄 Retrying after error for {row_index} (attempt {retry_count + 2}/{max_retries + 1})...")
                time.sleep(2)  # Wait before retry
                return self.find_and_click_get_image_button_in_iframe(row_index, retry_count + 1, max_retries)
            else:
                print(f"❌ All {max_retries + 1} attempts failed for {row_index}, proceeding to next PDF")
                return ""

    def generate_session_pdf_url(self):
        """Generate PDF URL using session-based approach with random number"""
        try:
            import random
            import time
            
            # Generate random number (using timestamp and random for uniqueness)
            timestamp = int(time.time() * 1000000) % 1000000  # Last 6 digits of microsecond timestamp
            random_part = random.randint(100000, 999999)      # 6-digit random number
            random_decimal = f"0.{timestamp}{random_part}"    # Create decimal like 0.795696294771366
            
            # Construct the session PDF URL
            base_url = "https://meckrod.manatron.com/Controls/printHelper.aspx"
            pdf_url = f"{base_url}?r={random_decimal}"
            
            print(f"   🔢 Generated random parameter: r={random_decimal}")
            return pdf_url
            
        except Exception as e:
            print(f"❌ Error generating session PDF URL: {e}")
            return ""

    def download_pdf_direct(self, pdf_url, row_identifier, use_browser_cookies=True):
        """Download PDF directly using requests with browser session cookies"""
        try:
            print(f"   📥 Attempting to download PDF from: {pdf_url}")
            
            import requests
            import os
            from datetime import datetime
            
            # Create downloads directory if it doesn't exist
            downloads_dir = os.path.join(os.getcwd(), "pdf_downloads")
            if not os.path.exists(downloads_dir):
                os.makedirs(downloads_dir)
                print(f"   📁 Created downloads directory: {downloads_dir}")
            
            # Generate filename based on row and timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"document_row_{row_identifier}_{timestamp}.pdf"
            file_path = os.path.join(downloads_dir, filename)
            
            # Prepare headers and cookies
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
            }
            cookies = None
            
            # Get browser cookies if requested
            if use_browser_cookies and self.driver:
                try:
                    print(f"   🍪 Capturing browser cookies for session...")
                    browser_cookies = self.driver.get_cookies()
                    
                    # Convert Selenium cookies to requests format
                    cookies = {}
                    for cookie in browser_cookies:
                        cookies[cookie['name']] = cookie['value']
                    
                    print(f"   🍪 Captured {len(cookies)} cookies: {list(cookies.keys())[:5]}...")
                    
                    # Also capture the referer from current page
                    try:
                        current_url = self.driver.current_url
                        headers['Referer'] = current_url
                        print(f"   🔗 Added referer: {current_url}")
                    except:
                        pass
                        
                except Exception as e:
                    print(f"   ⚠️ Could not capture browser cookies: {e}")
                    cookies = None
            
            print(f"   🌐 Making request to PDF URL with {'browser session' if cookies else 'no session'}...")
            response = requests.get(
                pdf_url, 
                stream=True, 
                headers=headers,
                cookies=cookies,
                timeout=30
            )
            response.raise_for_status()  # Raise exception for bad status codes
            
            # Check if response is actually a PDF
            content_type = response.headers.get('content-type', '').lower()
            content_preview = response.content[:1000].decode('utf-8', errors='ignore')
            
            # Check for error pages or HTML content
            if any(indicator in content_preview.lower() for indicator in ['<!doctype html', '<html', 'error.aspx', 'exception']):
                print(f"   ❌ Response is an error page, not a PDF!")
                print(f"   📄 Content preview: {content_preview[:200]}...")
                return ""  # Don't save error pages
            
            if 'pdf' not in content_type and 'application/pdf' not in content_type:
                print(f"   ⚠️ Response is not a PDF (Content-Type: {content_type})")
                print(f"   📄 Content preview: {content_preview[:100]}...")
                
                # Check if it starts with PDF header
                if not content_preview.startswith('%PDF'):
                    print(f"   ❌ Content does not start with PDF header, skipping download")
                    return ""
            
            # Write PDF content to file
            print(f"   💾 Writing PDF to file: {filename}")
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=1024):
                    if chunk:
                        f.write(chunk)
            
            # Verify file was created and has content
            if os.path.exists(file_path):
                file_size = os.path.getsize(file_path)
                if file_size > 0:
                    print(f"   ✅ PDF successfully downloaded: {file_path} ({file_size} bytes)")
                    return file_path
                else:
                    print(f"   ⚠️ PDF file is empty: {file_path}")
                    os.remove(file_path)  # Remove empty file
                    return ""
            else:
                print(f"   ❌ PDF file was not created: {file_path}")
                return ""
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error downloading PDF: {e}")
            return ""
        except Exception as e:
            print(f"❌ Error downloading PDF: {e}")
            return ""
    
    def cleanup_invalid_pdfs(self):
        """Remove any invalid PDF files (like error pages) from downloads directory"""
        try:
            import os
            
            downloads_dir = os.path.join(os.getcwd(), "pdf_downloads")
            if not os.path.exists(downloads_dir):
                return
            
            print(f"🧹 Cleaning up invalid PDF files in {downloads_dir}...")
            
            for filename in os.listdir(downloads_dir):
                if filename.endswith('.pdf'):
                    file_path = os.path.join(downloads_dir, filename)
                    
                    try:
                        with open(file_path, 'rb') as f:
                            content_start = f.read(1000).decode('utf-8', errors='ignore')
                        
                        # Check if this is actually an HTML error page
                        if any(indicator in content_start.lower() for indicator in ['<!doctype html', '<html', 'error.aspx', 'exception']):
                            print(f"   🗑️  Removing invalid PDF (HTML error page): {filename}")
                            os.remove(file_path)
                        elif not content_start.startswith('%PDF'):
                            print(f"   🗑️  Removing invalid PDF (no PDF header): {filename}")
                            os.remove(file_path)
                        else:
                            print(f"   ✅ Valid PDF: {filename}")
                    
                    except Exception as e:
                        print(f"   ⚠️ Error checking file {filename}: {e}")
            
        except Exception as e:
            print(f"❌ Error during PDF cleanup: {e}")

    def extract_multiple_pdfs_from_popup(self, row_index, get_image_button):
        """Extract and download multiple PDFs using dropdown selection approach"""
        try:
            print(f"🔄 Starting dropdown-based multi-PDF extraction for row {row_index}...")
            pdf_urls_downloaded = []
            
            # Get initial count of documents
            dropdown = self.driver.find_element(By.CSS_SELECTOR, 'select[name="ddlItems"][id="ddlItems"]')
            initial_options = dropdown.find_elements(By.TAG_NAME, 'option')
            total_documents = len(initial_options)
            
            print(f"   📋 Found {total_documents} documents in dropdown")
            
            # Step 2: Process each option by index (avoiding stale elements)
            for option_index in range(total_documents):
                pdf_count = option_index + 1
                print(f"   📄 Processing PDF #{pdf_count}/{total_documents}...")
                
                try:
                    # Re-establish iframe context before finding elements
                    print(f"   🔄 Re-establishing iframe context...")
                    try:
                        # Switch back to default content first
                        self.driver.switch_to.default_content()
                        # Find and switch to iframe again
                        iframe = self.driver.find_element(By.CSS_SELECTOR, 'iframe[src*="LTViewer.aspx"]')
                        self.driver.switch_to.frame(iframe)
                        print(f"   ✅ Successfully switched back to iframe")
                    except Exception as e:
                        print(f"   ⚠️ Could not switch to iframe: {e}")
                        continue
                        
                    # Re-find dropdown and options for each iteration to avoid staleness
                    print(f"   🔄 Re-finding dropdown elements...")
                    dropdown = self.driver.find_element(By.CSS_SELECTOR, 'select[name="ddlItems"][id="ddlItems"]')
                    options = dropdown.find_elements(By.TAG_NAME, 'option')
                    
                    if option_index >= len(options):
                        print(f"   ⚠️ Option index {option_index} out of range, skipping")
                        continue
                        
                    option = options[option_index]
                    
                    # Extract PDF name from option text
                    pdf_name = option.text.strip().replace(' ', '').replace('\t', '').replace('\n', '')
                    option_value = option.get_attribute('value')
                    
                    print(f"   📋 PDF name: {pdf_name} (value: {option_value})")
                    
                    # Navigation Strategy: Use Next button instead of dropdown (more reliable)
                    if pdf_count == 1:
                        # First PDF should already be loaded by default
                        print(f"   📋 Processing first PDF (already loaded by default)")
                    else:
                        # Navigate to PDF using Next button with precise one-by-one navigation
                        print(f"   ➡️ Navigating to PDF #{pdf_count} using Next button...")
                        
                        # Get current position before navigation
                        try:
                            current_selected = dropdown.find_element(By.CSS_SELECTOR, 'option[selected]')
                            current_index = int(current_selected.get_attribute('value'))
                            print(f"   📍 Current position: {current_index}, Target: {option_index}")
                        except Exception as pos_e:
                            print(f"   ⚠️ Could not get current position: {pos_e}")
                            current_index = option_index - 1  # Assume we're one behind
                        
                        # Find and click the Next button using exact HTML structure
                        next_button_selectors = [
                            'input#_imgNext[type="image"][title="Next"][src*="nextsmall.gif"]',  # Exact match from HTML
                            'input#_imgNext[type="image"][title="Next"]',
                            'input[id="_imgNext"]',
                            '#listBar input#_imgNext',
                            'input[title="Next"][onclick*="changeSelect(1)"]'
                        ]
                        
                        navigation_success = False
                        for selector in next_button_selectors:
                            try:
                                next_button = self.driver.find_element(By.CSS_SELECTOR, selector)
                                if next_button.is_enabled() and not next_button.get_attribute('disabled'):
                                    print(f"   ✅ Found Next button with selector: {selector}")
                                    
                                    # Method 1: Use changeSelect JavaScript function with position verification
                                    try:
                                        print(f"   🔄 Attempting changeSelect(1) navigation...")
                                        self.driver.execute_script("changeSelect(1); return false;")
                                        
                                        # Wait for navigation to complete
                                        time.sleep(2)
                                        
                                        # Verify we moved by exactly 1 position
                                        try:
                                            new_selected = dropdown.find_element(By.CSS_SELECTOR, 'option[selected]')
                                            new_index = int(new_selected.get_attribute('value'))
                                            if new_index == current_index + 1:
                                                print(f"   ✅ Navigation confirmed: moved from {current_index} to {new_index}")
                                                navigation_success = True
                                                break
                                            else:
                                                print(f"   ⚠️ Navigation overshot: expected {current_index + 1}, got {new_index}")
                                                # Try to correct by selecting the exact target
                                                self.driver.execute_script(f"arguments[0].selectedIndex = {option_index}; arguments[0].dispatchEvent(new Event('change'));", dropdown)
                                                print(f"   🔧 Corrected to target position {option_index}")
                                                navigation_success = True
                                                break
                                        except Exception as verify_e:
                                            print(f"   ⚠️ Could not verify navigation: {verify_e}")
                                            navigation_success = True  # Assume it worked
                                            break
                                            
                                    except Exception as js_e:
                                        print(f"   ⚠️ changeSelect(1) failed: {js_e}")
                                        
                                        # Method 2: Direct button click with verification
                                        try:
                                            print(f"   🔄 Attempting direct button click...")
                                            next_button.click()
                                            
                                            # Wait for navigation to complete
                                            time.sleep(2)
                                            
                                            # Verify we moved by exactly 1 position
                                            try:
                                                new_selected = dropdown.find_element(By.CSS_SELECTOR, 'option[selected]')
                                                new_index = int(new_selected.get_attribute('value'))
                                                if new_index == current_index + 1:
                                                    print(f"   ✅ Navigation confirmed: moved from {current_index} to {new_index}")
                                                    navigation_success = True
                                                    break
                                                else:
                                                    print(f"   ⚠️ Navigation overshot: expected {current_index + 1}, got {new_index}")
                                                    # Try to correct by selecting the exact target
                                                    self.driver.execute_script(f"arguments[0].selectedIndex = {option_index}; arguments[0].dispatchEvent(new Event('change'));", dropdown)
                                                    print(f"   🔧 Corrected to target position {option_index}")
                                                    navigation_success = True
                                                    break
                                            except Exception as verify_e:
                                                print(f"   ⚠️ Could not verify navigation: {verify_e}")
                                                navigation_success = True  # Assume it worked
                                                break
                                                
                                        except Exception as click_e:
                                            print(f"   ⚠️ Direct click failed: {click_e}")
                                            
                                            # Method 3: JavaScript click on element with verification
                                            try:
                                                print(f"   🔄 Attempting JavaScript click...")
                                                self.driver.execute_script("arguments[0].click();", next_button)
                                                
                                                # Wait for navigation to complete
                                                time.sleep(2)
                                                
                                                # Verify we moved by exactly 1 position
                                                try:
                                                    new_selected = dropdown.find_element(By.CSS_SELECTOR, 'option[selected]')
                                                    new_index = int(new_selected.get_attribute('value'))
                                                    if new_index == current_index + 1:
                                                        print(f"   ✅ Navigation confirmed: moved from {current_index} to {new_index}")
                                                        navigation_success = True
                                                        break
                                                    else:
                                                        print(f"   ⚠️ Navigation overshot: expected {current_index + 1}, got {new_index}")
                                                        # Try to correct by selecting the exact target
                                                        self.driver.execute_script(f"arguments[0].selectedIndex = {option_index}; arguments[0].dispatchEvent(new Event('change'));", dropdown)
                                                        print(f"   🔧 Corrected to target position {option_index}")
                                                        navigation_success = True
                                                        break
                                                except Exception as verify_e:
                                                    print(f"   ⚠️ Could not verify navigation: {verify_e}")
                                                    navigation_success = True  # Assume it worked
                                                    break
                                                    
                                            except Exception as js_click_e:
                                                print(f"   ⚠️ JavaScript click failed: {js_click_e}")
                                else:
                                    print(f"   ⚠️ Next button found but disabled: {selector}")
                            except Exception as e:
                                print(f"   ⚠️ Next button selector failed: {selector} - {e}")
                                continue
                        
                        # Fallback to dropdown if navigation fails
                        if not navigation_success:
                            print(f"   🔄 Next button navigation failed, using dropdown fallback...")
                            try:
                                self.driver.execute_script("arguments[0].selected = true", option)
                                # Try simple dropdown change without imageChange
                                dropdown.click()
                                print(f"   ✅ Used dropdown fallback for PDF {pdf_count}")
                            except Exception as dropdown_e:
                                print(f"   ❌ Dropdown fallback also failed: {dropdown_e}")
                                continue
                    
                    # Enhanced waiting strategy - ensure document loads properly after navigation
                    print(f"   ⏳ Waiting for document to load completely after navigation...")
                    
                    # Progressive wait with validation
                    for wait_attempt in range(3):
                        print(f"   ⏰ Wait attempt {wait_attempt + 1}/3 - waiting 5 seconds...")
                        time.sleep(5)
                        
                        # Check if Get Image Now button is available (indicates page loaded)
                        try:
                            test_button = self.driver.find_element(By.CSS_SELECTOR, 'input#btnProcessNow[type="button"]')
                            if test_button.is_enabled():
                                print(f"   ✅ Document loaded - Get Image Now button is ready")
                                break
                        except:
                            print(f"   ⏳ Document still loading - continuing wait...")
                            continue
                    else:
                        print(f"   ⚠️ Document loading validation incomplete, proceeding anyway...")
                    
                    # Re-find "Get Image Now" button for each click using enhanced strategies
                    print(f"   🖱️ Finding and clicking 'Get Image Now' for {pdf_name}...")
                    
                    # Wait a moment for elements to be ready after iframe switch
                    time.sleep(1)
                    
                    # Use our comprehensive enhanced button finding strategy
                    success = self.find_and_click_get_image_button_in_iframe(f"{row_index}_dropdown_{pdf_count}")
                    
                    if not success:
                        print(f"   ❌ Enhanced strategies failed, trying JavaScript fallback...")
                        
                        # Enhanced JavaScript fallback using exact button structure from user's HTML
                        js_fallback_scripts = [
                            # Exact structure targeting from user's HTML
                            "var btn = document.querySelector('div#pnlPrintNow table#btnProcessNow__2 table#btnProcessNow__1 td#btnProcessNow__5 input#btnProcessNow[type=\"button\"][value=\"Get Image Now\"][accesskey=\"N\"]'); if(btn && !btn.disabled) { btn.click(); return true; }",
                            "var btn = document.querySelector('div#pnlPrintNow input#btnProcessNow[type=\"button\"][value=\"Get Image Now\"][accesskey=\"N\"]'); if(btn && !btn.disabled) { btn.click(); return true; }",
                            "var btn = document.querySelector('input#btnProcessNow[accesskey=\"N\"][value=\"Get Image Now\"]'); if(btn && !btn.disabled) { btn.click(); return true; }",
                            # Infragistics attribute targeting
                            "var btn = document.querySelector('input[ig_b=\"btnProcessNow\"][type=\"button\"]'); if(btn && !btn.disabled) { btn.click(); return true; }",
                            "var btn = document.querySelector('td[ig_b=\"btnProcessNow\"] input[type=\"button\"]'); if(btn && !btn.disabled) { btn.click(); return true; }",
                            # Progressive fallbacks
                            "var btn = document.getElementById('btnProcessNow'); if(btn && !btn.disabled) { btn.click(); return true; }",
                            "var btn = document.querySelector('table#btnProcessNow__2 input#btnProcessNow'); if(btn && !btn.disabled) { btn.click(); return true; }",
                            "var btn = document.querySelector('input[value=\"Get Image Now\"]'); if(btn && !btn.disabled) { btn.click(); return true; }",
                            # Container-based fallbacks
                            "var btns = document.querySelectorAll('#pnlPrintNow input[type=\"button\"]'); for(var i=0; i<btns.length; i++) { if(!btns[i].disabled && btns[i].value.includes('Image')) { btns[i].click(); return true; } }",
                            # Final fallback - click any visible enabled button with Image in value
                            "var btns = document.querySelectorAll('input[type=\"button\"]'); for(var i=0; i<btns.length; i++) { if(!btns[i].disabled && (btns[i].value.includes('Image') || btns[i].id.includes('Process'))) { btns[i].click(); return true; } }"
                        ]
                        
                        for script in js_fallback_scripts:
                            try:
                                result = self.driver.execute_script(script)
                                if result:
                                    print(f"   ✅ JavaScript fallback successful!")
                                    success = True
                                    break
                            except Exception as e:
                                print(f"   ⚠️ JavaScript fallback attempt failed: {e}")
                                continue
                    
                    if not success:
                        print(f"   ❌ All button finding strategies failed for dropdown {pdf_count}")
                        continue
                    
                    # Capture PDF URL using CDP interceptors
                    pdf_url = self.capture_pdf_url_with_cdp_interceptors(15)
                    
                    if pdf_url:
                        print(f"   🎯 Found PDF URL: {pdf_url}")
                        
                        # Download PDF with extracted name
                        filename_identifier = f"{row_index}_{pdf_name}_pdf{pdf_count}"
                        pdf_path = self.download_pdf_direct(pdf_url, filename_identifier)
                        
                        if pdf_path:
                            print(f"   ✅ Downloaded: {pdf_path}")
                            pdf_urls_downloaded.append(pdf_url)
                        else:
                            print(f"   ❌ Failed to download PDF {pdf_count}")
                    else:
                        print(f"   ⚠️ No PDF URL captured for {pdf_name}")
                    
                    # Close any popup that might have appeared
                    print(f"   🔄 Closing popup if present...")
                    self.close_pdf_popup()
                    
                    # Short pause between PDFs
                    time.sleep(2)
                    
                except Exception as e:
                    print(f"   ❌ Error processing PDF {pdf_count} ({pdf_name}): {e}")
                    # Try to close popup and continue
                    self.close_pdf_popup()
                    continue
            
            print(f"   🎉 Completed dropdown-based extraction: {len(pdf_urls_downloaded)} PDFs downloaded")
            return pdf_urls_downloaded
            
        except Exception as e:
            print(f"❌ Error in dropdown-based multi-PDF extraction: {e}")
            return []
    
    def extract_current_pdf_name(self):
        """Extract the current PDF name from the dropdown selection"""
        try:
            # Find the dropdown select element
            dropdown = self.driver.find_element(By.CSS_SELECTOR, 'select[name="ddlItems"][id="ddlItems"]')
            
            # Get the selected option
            selected_option = dropdown.find_element(By.CSS_SELECTOR, 'option[selected="selected"]')
            pdf_name = selected_option.text.strip()
            
            # Clean up the name (remove extra spaces)
            pdf_name = pdf_name.replace(' ', '').replace('\t', '').replace('\n', '')
            
            return pdf_name
            
        except Exception as e:
            print(f"   ⚠️ Could not extract PDF name from dropdown: {e}")
            try:
                # Fallback: try to get any selected option
                dropdown = self.driver.find_element(By.CSS_SELECTOR, 'select#ddlItems')
                selected_value = dropdown.get_attribute('value')
                return selected_value
            except:
                return None
    
    def close_pdf_popup(self):
        """Close any PDF popup that might be open using the close button"""
        try:
            # Look for multiple possible close button selectors
            close_selectors = [
                'img[alt="Close"][mkr="Close"]',
                'img[data-ig*="Close"]', 
                'img[src*="igdw_Close.gif"]',
                '[data-ig*="Close"]',
                '.igdw_ElectricBlue *[title*="Close"]',
                'img[alt="Close"]'
            ]
            
            for selector in close_selectors:
                try:
                    close_button = self.driver.find_element(By.CSS_SELECTOR, selector)
                    if close_button.is_displayed():
                        print(f"   ❌ Found close button with selector: {selector}")
                        close_button.click()
                        print(f"   ✅ Successfully closed popup")
                        time.sleep(1)  # Wait for popup to close
                        return True
                except:
                    continue
            
            # If no specific close button found, try ESC key
            print(f"   ⌨️ No close button found, trying ESC key...")
            from selenium.webdriver.common.keys import Keys
            self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
            time.sleep(1)
            return True
            
        except Exception as e:
            print(f"   ⚠️ Could not close popup: {e}")
            return False
    
    def click_next_pdf_button(self):
        """Click the Next button and return True if successful, False if disabled/not found"""
        try:
            # Look for the Next button
            next_button = self.driver.find_element(By.CSS_SELECTOR, 'input[type="image"][id="_imgNext"][title="Next"]')
            
            # Check if button is disabled
            is_disabled = next_button.get_attribute('disabled')
            is_readonly = next_button.get_attribute('readonly')
            src_path = next_button.get_attribute('src')
            
            # Check if the button is disabled (either via attributes or disabled icon)
            if is_disabled or is_readonly or 'disabled' in src_path.lower():
                print(f"   🔒 Next button is disabled - no more documents")
                return False
            
            # Click the Next button
            print(f"   ➡️ Clicking Next button...")
            next_button.click()
            return True
            
        except Exception as e:
            print(f"   ⚠️ Could not click Next button: {e}")
            return False

    def capture_pdf_url_with_cdp_interceptors(self, wait_seconds=20):
        """Enhanced CDP monitoring with request/response interceptors to capture session URLs"""
        print(f"🚀 Using CDP interceptors to capture network requests for {wait_seconds} seconds...")
        
        captured_requests = []
        captured_responses = []
        session_urls = []
        
        try:
            # Enable CDP Network monitoring
            self.driver.execute_cdp_cmd("Network.enable", {})
            self.driver.execute_cdp_cmd("Network.clearBrowserCache", {})
            print(f"   ✅ CDP Network interceptors enabled")
            
            start_time = time.time()
            while time.time() - start_time < wait_seconds:
                remaining = wait_seconds - (time.time() - start_time)
                
                try:
                    # Get browser performance logs for network events
                    logs = self.driver.get_log('performance')
                    
                    for log_entry in logs:
                        try:
                            message = log_entry.get('message', {})
                            if isinstance(message, str):
                                import json
                                message = json.loads(message)
                            
                            message_data = message.get('message', {})
                            method = message_data.get('method', '')
                            params = message_data.get('params', {})
                            
                            # Capture Network.requestWillBeSent events
                            if method == 'Network.requestWillBeSent':
                                request_data = params.get('request', {})
                                request_url = request_data.get('url', '')
                                request_id = params.get('requestId', '')
                                
                                if any(keyword in request_url.lower() for keyword in ['printhelper.aspx', 'ltviewer.aspx']):
                                    request_info = {
                                        'id': request_id,
                                        'url': request_url,
                                        'method': request_data.get('method', 'GET'),
                                        'timestamp': time.time(),
                                        'type': 'request'
                                    }
                                    captured_requests.append(request_info)
                                    print(f"   📡 INTERCEPTED REQUEST: {request_url}")
                                    
                                    # Prioritize URLs with session parameters
                                    if '?r=' in request_url and 'printhelper.aspx' in request_url.lower():
                                        session_urls.append(request_url)
                                        print(f"   🎯 FOUND SESSION URL: {request_url}")
                            
                            # Capture Network.responseReceived events  
                            elif method == 'Network.responseReceived':
                                response_data = params.get('response', {})
                                response_url = response_data.get('url', '')
                                request_id = params.get('requestId', '')
                                status_code = response_data.get('status', 0)
                                
                                if any(keyword in response_url.lower() for keyword in ['printhelper.aspx', 'ltviewer.aspx']):
                                    response_info = {
                                        'id': request_id,
                                        'url': response_url,
                                        'status': status_code,
                                        'content_type': response_data.get('headers', {}).get('Content-Type', ''),
                                        'timestamp': time.time(),
                                        'type': 'response'
                                    }
                                    captured_responses.append(response_info)
                                    print(f"   📡 INTERCEPTED RESPONSE: {response_url} (Status: {status_code})")
                                    
                                    # Prioritize PDF responses with session parameters
                                    if '?r=' in response_url and 'printhelper.aspx' in response_url.lower():
                                        if status_code == 200:
                                            session_urls.append(response_url)
                                            print(f"   🎯 FOUND SUCCESSFUL SESSION URL: {response_url}")
                        
                        except Exception as e:
                            continue  # Skip problematic log entries
                
                except Exception as e:
                    print(f"   ⚠️ Error reading performance logs: {e}")
                
                # Print progress and check for session URLs
                if session_urls:
                    print(f"   ⏳ Monitoring... {remaining:.1f}s remaining, found {len(session_urls)} session URLs")
                    # Return immediately if we found a session URL
                    if remaining < wait_seconds * 0.7:  # After 30% of wait time, return if found
                        break
                else:
                    print(f"   ⏳ Monitoring... {remaining:.1f}s remaining, {len(captured_requests)} requests, {len(captured_responses)} responses")
                
                time.sleep(1)  # Check every second
            
            # Process results
            print(f"   📊 Capture Summary:")
            print(f"      🔗 Total Requests: {len(captured_requests)}")
            print(f"      📥 Total Responses: {len(captured_responses)}")
            print(f"      🎯 Session URLs: {len(session_urls)}")
            
            if session_urls:
                # Return the most recent session URL
                final_url = session_urls[-1]
                print(f"   🏆 FINAL SESSION URL: {final_url}")
                
                # Show the request chain for debugging
                print(f"   📋 Request Chain (last 5 events):")
                all_events = sorted(captured_requests + captured_responses, key=lambda x: x['timestamp'])
                for i, event in enumerate(all_events[-5:], 1):
                    event_type = event['type'].upper()
                    url = event['url'][:80] + '...' if len(event['url']) > 80 else event['url']
                    print(f"      {i}. {event_type}: {url}")
                
                return final_url
            
            elif captured_requests or captured_responses:
                # If no session URLs but we have printHelper requests, try to construct one
                print(f"   🔧 No session URLs found, checking recent printHelper requests...")
                recent_requests = [r for r in captured_requests + captured_responses if 'printhelper' in r['url'].lower()]
                
                if recent_requests:
                    base_url = recent_requests[-1]['url']
                    print(f"   🔧 Found printHelper URL without session: {base_url}")
                    return base_url
            
            print(f"   ❌ No printHelper URLs captured during monitoring")
            return ""
            
        except Exception as e:
            print(f"❌ Error in CDP interceptor monitoring: {e}")
            return ""

    def capture_pdf_url_from_popup_history(self, row_index):
        """Capture PDF URL using popup-and-capture strategy based on user's network analysis"""
        try:
            print(f"🔍 Implementing popup-and-capture strategy for {row_index}...")
            
            # Step 1: Wait for popup to appear and load completely
            print(f"   ⏳ Waiting for popup to load completely (10 seconds)...")
            time.sleep(10)
            
            # Step 2: Check for new windows that might have opened
            initial_windows = set(self.driver.window_handles)
            current_window = self.driver.current_window_handle
            
            print(f"   🔍 Checking for new popup windows...")
            
            # Wait up to 15 seconds for new window to appear
            new_window = None
            for attempt in range(15):
                try:
                    current_windows = set(self.driver.window_handles)
                    new_windows = current_windows - initial_windows
                    
                    if new_windows:
                        new_window = list(new_windows)[0]
                        print(f"   ✅ Found new popup window!")
                        break
                    
                    time.sleep(1)
                    
                except Exception as e:
                    print(f"   ⚠️ Error checking windows: {e}")
                    time.sleep(1)
            
            # Step 3: If new window opened, get its URL
            if new_window:
                try:
                    print(f"   🔄 Switching to popup window...")
                    self.driver.switch_to.window(new_window)
                    
                    # Wait for content to load
                    time.sleep(3)
                    
                    popup_url = self.driver.current_url
                    print(f"   📄 Popup URL: {popup_url}")
                    
                    # Check if this is the final PDF URL (contains printHelper.aspx?r=)
                    if 'printHelper.aspx' in popup_url and '?r=' in popup_url:
                        print(f"   🎯 Found final PDF URL in popup: {popup_url}")
                        
                        # Close popup quickly
                        try:
                            self.driver.close()
                            print(f"   ✅ Closed popup window")
                        except:
                            pass
                        
                        # Switch back to main window
                        self.driver.switch_to.window(current_window)
                        
                        return popup_url
                    
                    else:
                        print(f"   🔍 Popup URL is not final PDF, checking page content...")
                        
                        # Look for the actual PDF URL in the popup content
                        popup_html = self.driver.page_source
                        
                        # Search for printHelper URLs with r= parameter
                        import re
                        patterns = [
                            r'https?://[^\s"<>]+printHelper\.aspx\?r=[0-9.]+[^\s"<>]*',
                            r'["\']([^"\']*printHelper\.aspx\?r=[0-9.]+[^"\']*)["\']',
                            r'printHelper\.aspx\?r=[0-9.]+'
                        ]
                        
                        for pattern in patterns:
                            matches = re.findall(pattern, popup_html, re.IGNORECASE)
                            for match in matches:
                                if isinstance(match, tuple):
                                    match = match[0] if match[0] else match[-1]
                                
                                if match and 'printHelper.aspx' in match and 'r=' in match:
                                    # Construct full URL if relative
                                    if match.startswith('http'):
                                        final_url = match
                                    else:
                                        final_url = f"https://meckrod.manatron.com/Controls/{match}"
                                    
                                    print(f"   🎯 Found PDF URL in popup content: {final_url}")
                                    
                                    # Close popup quickly
                                    try:
                                        self.driver.close()
                                        print(f"   ✅ Closed popup window")
                                    except:
                                        pass
                                    
                                    # Switch back to main window
                                    self.driver.switch_to.window(current_window)
                                    
                                    return final_url
                        
                        # If no PDF URL found in content, close popup
                        try:
                            self.driver.close()
                            print(f"   ⚠️ No PDF URL found in popup, closed window")
                        except:
                            pass
                        
                        # Switch back to main window
                        self.driver.switch_to.window(current_window)
                
                except Exception as e:
                    print(f"   ❌ Error processing popup window: {e}")
                    try:
                        self.driver.switch_to.window(current_window)
                    except:
                        pass
            
            # Step 4: If no new window, try to extract from browser's network history via performance logs
            print(f"   📡 No popup window found, checking browser network history...")
            
            try:
                # Get performance logs which contain network requests
                perf_logs = self.driver.get_log('performance')
                
                pdf_urls = []
                for log_entry in perf_logs:
                    try:
                        message = log_entry.get('message', {})
                        if isinstance(message, str):
                            import json
                            message = json.loads(message)
                        
                        message_data = message.get('message', {})
                        method = message_data.get('method', '')
                        
                        # Look for network responses that contain PDF URLs
                        if method == 'Network.responseReceived':
                            params = message_data.get('params', {})
                            response = params.get('response', {})
                            url = response.get('url', '')
                            
                            # Check for printHelper URLs with session parameters
                            if 'printHelper.aspx' in url and '?r=' in url:
                                pdf_urls.append(url)
                                print(f"   📡 Found PDF URL in network history: {url}")
                        
                        elif method == 'Network.requestWillBeSent':
                            params = message_data.get('params', {})
                            request = params.get('request', {})
                            url = request.get('url', '')
                            
                            if 'printHelper.aspx' in url and '?r=' in url:
                                pdf_urls.append(url)
                                print(f"   📡 Found PDF URL in network history: {url}")
                    
                    except Exception as e:
                        continue
                
                if pdf_urls:
                    # Return the most recent PDF URL (last one in the list)
                    final_pdf_url = pdf_urls[-1]
                    print(f"   🎯 Returning final PDF URL from network history: {final_pdf_url}")
                    return final_pdf_url
            
            except Exception as e:
                print(f"   ⚠️ Error accessing performance logs: {e}")
            
            print(f"   ❌ Could not capture PDF URL with popup strategy")
            return ""
            
        except Exception as e:
            print(f"❌ Error in popup-and-capture strategy for {row_index}: {e}")
            return ""

    def capture_pdf_url_from_network_requests(self, wait_seconds=40):
        """Monitor network requests to capture the actual PDF URL after button click"""
        try:
            print(f"🔍 Monitoring network requests for {wait_seconds} seconds using enhanced CDP...")
            
            pdf_urls_found = []
            monitored_requests = set()  # Track requests we've already seen
            
            # Enable comprehensive network monitoring
            try:
                self.driver.execute_cdp_cmd('Network.enable', {})
                self.driver.execute_cdp_cmd('Network.clearBrowserCache', {})
                print(f"   ✅ Enhanced network monitoring enabled")
            except Exception as e:
                print(f"   ⚠️ Could not enable enhanced network monitoring: {e}")
            
            # Monitor network requests for the specified duration
            start_time = time.time()
            check_interval = 2  # Check every 2 seconds
            
            while (time.time() - start_time) < wait_seconds:
                try:
                    # Strategy 1: Get network events via CDP
                    try:
                        # Get network events using CDP  
                        network_events = self.driver.execute_cdp_cmd('Network.getAllNetworkEntries', {})
                        print(f"   📊 Found {len(network_events.get('entries', []))} network entries")
                        
                        for entry in network_events.get('entries', []):
                            request_url = entry.get('request', {}).get('url', '')
                            if 'printHelper.aspx' in request_url or 'PrintHelper.aspx' in request_url:
                                if request_url not in monitored_requests:
                                    monitored_requests.add(request_url)
                                    pdf_urls_found.append(request_url)
                                    print(f"   📡 Found PDF URL via CDP: {request_url}")
                    
                    except Exception as e:
                        # CDP method might not work, continue with other methods
                        pass
                    
                    # Strategy 2: Browser logs for network activity
                    try:
                        logs = self.driver.get_log('browser')
                        
                        for log_entry in logs:
                            message = log_entry.get('message', '')
                            level = log_entry.get('level', '')
                            
                            # Look for network-related messages that might contain PDF URLs
                            # Based on real network data: printHelper.aspx?r=0.795696294771366
                            if 'printHelper.aspx' in message or 'PrintHelper.aspx' in message:
                                print(f"   📡 Found printHelper in browser log [{level}]: {message[:200]}...")
                                
                                # Extract URL from the message using regex
                                # Match both PrintHelper.aspx (capital P) and printHelper.aspx (lowercase p)
                                import re
                                url_patterns = [
                                    r'https?://[^\s"<>]+printHelper\.aspx\?r=[0-9.]+[^\s"<>]*',  # Priority: printHelper.aspx?r=
                                    r'https?://[^\s"<>]+PrintHelper\.aspx\?[^\s"<>]*',           # PrintHelper.aspx with params
                                    r'https?://[^\s"<>]+printHelper\.aspx[^\s"<>]*',             # Any printHelper.aspx
                                    r'https?://[^\s"<>]+PrintHelper\.aspx[^\s"<>]*'              # Any PrintHelper.aspx
                                ]
                                
                                urls = []
                                for pattern in url_patterns:
                                    matches = re.findall(pattern, message, re.IGNORECASE)
                                    urls.extend(matches)
                                
                                for url in urls:
                                    if url not in monitored_requests:
                                        monitored_requests.add(url)
                                        pdf_urls_found.append(url)
                                        print(f"   📡 Extracted PDF URL from browser log: {url}")
                    
                    except Exception as e:
                        pass  # Browser logs might not be available
                    
                    # Strategy 3: Performance logs for network requests
                    try:
                        perf_logs = self.driver.get_log('performance')
                        
                        for log_entry in perf_logs:
                            message = log_entry.get('message', {})
                            if isinstance(message, str):
                                import json
                                try:
                                    message = json.loads(message)
                                except:
                                    continue
                            
                            message_data = message.get('message', {})
                            method = message_data.get('method', '')
                            
                            # Look for network response received events
                            if method in ['Network.responseReceived', 'Network.requestWillBeSent']:
                                params = message_data.get('params', {})
                                
                                if method == 'Network.responseReceived':
                                    url = params.get('response', {}).get('url', '')
                                else:  # requestWillBeSent
                                    url = params.get('request', {}).get('url', '')
                                
                                if url and ('printHelper.aspx' in url or 'PrintHelper.aspx' in url):
                                    if url not in monitored_requests:
                                        monitored_requests.add(url)
                                        pdf_urls_found.append(url)
                                        print(f"   📡 Found PDF URL via performance log ({method}): {url}")
                    
                    except Exception as e:
                        pass  # Performance logs might not be available
                    
                    # Alternative approach: Check current page source for new URLs
                    try:
                        current_html = self.driver.page_source
                        
                        # Look for printHelper URLs in the current page
                        # Based on real network data: PrintHelper.aspx?t=ond&id=162243956 and printHelper.aspx?r=0.795696294771366
                        import re
                        url_patterns = [
                            # Priority patterns for the final PDF URL
                            r'printHelper\.aspx\?r=[0-9.]+[^"\'\s<>]*',                                    # printHelper.aspx?r=number
                            r'data\s*=\s*["\']([^"\']*printHelper\.aspx\?r=[0-9.]+[^"\']*)["\']',        # in data attributes
                            r'href\s*=\s*["\']([^"\']*printHelper\.aspx\?r=[0-9.]+[^"\']*)["\']',        # in href attributes
                            
                            # General patterns for both cases
                            r'data\s*=\s*["\']([^"\']*[Pp]rintHelper\.aspx[^"\']*)["\']',                # data attributes
                            r'href\s*=\s*["\']([^"\']*[Pp]rintHelper\.aspx[^"\']*)["\']',                # href attributes  
                            r'src\s*=\s*["\']([^"\']*[Pp]rintHelper\.aspx[^"\']*)["\']',                 # src attributes
                            r'[Pp]rintHelper\.aspx\?[^"\'\s<>]*',                                         # Any PrintHelper with params
                            r'[Pp]rintHelper\.aspx[^"\'\s<>]*'                                            # Any PrintHelper
                        ]
                        
                        for pattern in url_patterns:
                            matches = re.findall(pattern, current_html, re.IGNORECASE)
                            for match in matches:
                                if isinstance(match, tuple):
                                    match = match[0] if match[0] else (match[1] if len(match) > 1 else match[-1])
                                
                                if match and 'printHelper.aspx' in match and match not in monitored_requests:
                                    # Construct full URL if it's relative
                                    if match.startswith('http'):
                                        full_url = match
                                    else:
                                        # Use proper base URL for the Controls directory
                                        base_url = "https://meckrod.manatron.com/Controls"
                                        full_url = f"{base_url}/{match}" if not match.startswith('/') else f"https://meckrod.manatron.com{match}"
                                    
                                    monitored_requests.add(full_url)
                                    pdf_urls_found.append(full_url)
                                    print(f"   📡 Found PDF URL in page source: {match} -> Full URL: {full_url}")
                    
                    except Exception as e:
                        pass  # HTML parsing might fail
                    
                    # Check for new browser windows/tabs that might contain PDF content
                    try:
                        all_windows = self.driver.window_handles
                        current_window = self.driver.current_window_handle
                        
                        for window in all_windows:
                            if window != current_window:
                                try:
                                    # Briefly switch to check URL
                                    self.driver.switch_to.window(window)
                                    window_url = self.driver.current_url
                                    
                                    if 'printHelper.aspx' in window_url and window_url not in monitored_requests:
                                        monitored_requests.add(window_url)
                                        pdf_urls_found.append(window_url)
                                        print(f"   📡 Found PDF URL in new window: {window_url}")
                                    
                                    # Check window HTML for embedded PDF URLs
                                    window_html = self.driver.page_source
                                    if 'printHelper.aspx' in window_html:
                                        import re
                                        embedded_urls = re.findall(r'printHelper\.aspx[^"\'\s<>]*', window_html)
                                        for url in embedded_urls:
                                            if '?' in url and url not in monitored_requests:
                                                monitored_requests.add(url)
                                                pdf_urls_found.append(url)
                                                print(f"   📡 Found embedded PDF URL: {url}")
                                
                                except Exception as e:
                                    continue  # Skip problematic windows
                                finally:
                                    try:
                                        self.driver.switch_to.window(current_window)
                                    except:
                                        pass
                    
                    except Exception as e:
                        pass  # Window handling might fail
                    
                    # If we found URLs with parameters, return the best one immediately
                    # Priority: printHelper.aspx?r= (the final PDF URL from network chain)
                    if pdf_urls_found:
                        for url in pdf_urls_found:
                            if '?' in url and 'r=' in url and 'printhelper.aspx' in url.lower():
                                # Ensure it's a full URL before returning
                                if not url.startswith('http'):
                                    url = f"https://meckrod.manatron.com/Controls/{url}" if not url.startswith('/') else f"https://meckrod.manatron.com{url}"
                                print(f"   ✅ Found FINAL PDF URL with r= parameter (early return): {url}")
                                return url
                        
                        # Secondary priority: any URL with parameters
                        for url in pdf_urls_found:
                            if '?' in url and ('r=' in url or 't=' in url or 'err=' in url or 'id=' in url) and 'printhelper.aspx' in url.lower():
                                # Ensure it's a full URL before returning
                                if not url.startswith('http'):
                                    url = f"https://meckrod.manatron.com/Controls/{url}" if not url.startswith('/') else f"https://meckrod.manatron.com{url}"
                                print(f"   ✅ Found PDF URL with parameters (early return): {url}")
                                return url
                    
                    # Wait before next check
                    time.sleep(check_interval)
                    elapsed = time.time() - start_time
                    remaining = wait_seconds - elapsed
                    if remaining > 0:
                        print(f"   ⏳ Monitoring... {remaining:.1f}s remaining, found {len(pdf_urls_found)} URLs")
                
                except KeyboardInterrupt:
                    print(f"   ⚠️ Monitoring interrupted by user")
                    break
                except Exception as e:
                    print(f"   ⚠️ Error during monitoring: {e}")
                    time.sleep(1)
                    continue
            
            # Return the best URL found using real network data prioritization
            if pdf_urls_found:
                print(f"   📊 Found {len(pdf_urls_found)} total PDF URLs: {[url[:50]+'...' if len(url) > 50 else url for url in pdf_urls_found[:3]]}")
                
                # HIGHEST PRIORITY: Final PDF URL printHelper.aspx?r=number (like printHelper.aspx?r=0.795696294771366)
                for url in pdf_urls_found:
                    if '?' in url and 'r=' in url and 'printHelper.aspx' in url:
                        print(f"   ✅ Returning FINAL PDF URL (printHelper.aspx?r=): {url}")
                        return url
                
                # SECONDARY: Intermediate URL PrintHelper.aspx with params (like PrintHelper.aspx?t=ond&id=162243956)
                for url in pdf_urls_found:
                    if '?' in url and ('t=' in url or 'id=' in url) and 'PrintHelper.aspx' in url:
                        print(f"   ✅ Returning intermediate PDF URL (PrintHelper.aspx): {url}")
                        return url
                
                # TERTIARY: Any URL with r= parameter 
                for url in pdf_urls_found:
                    if '?' in url and 'r=' in url:
                        print(f"   ✅ Returning PDF URL with r= parameter: {url}")
                        return url
                
                # FALLBACK: Any URL with query parameters
                for url in pdf_urls_found:
                    if '?' in url:
                        print(f"   ✅ Returning PDF URL with query string: {url}")
                        return url
                
                # LAST RESORT: Any printHelper URL
                print(f"   ✅ Returning basic PDF URL: {pdf_urls_found[0]}")
                return pdf_urls_found[0]
            
            print(f"   ⚠️ No PDF URLs found in network monitoring after {wait_seconds} seconds")
            return ""
            
        except Exception as e:
            print(f"❌ Error monitoring network requests: {e}")
            return ""

    def extract_pdf_download_url(self):
        """Extract PDF download URL from the popup window after clicking 'Get Image Now'"""
        try:
            print(f"🔍 Extracting PDF download URL from current page...")
            
            # Get current page HTML
            current_html = self.driver.page_source
            print(f"📊 Current page HTML length: {len(current_html)} characters")
            
            # Parse with BeautifulSoup
            soup = BeautifulSoup(current_html, 'html.parser')
            
            # Strategy 1: Look for <object> tag with data="printHelper.aspx..."
            print(f"🔍 Looking for <object> tag with PDF data...")
            object_tags = soup.find_all('object', {'type': 'application/pdf'})
            
            for obj in object_tags:
                data_url = obj.get('data')
                if data_url and 'printHelper.aspx' in data_url:
                    print(f"✅ Found PDF object with data: {data_url}")
                    
                    # Construct full URL if it's relative
                    if data_url.startswith('printHelper.aspx'):
                        base_url = self.driver.current_url
                        if base_url.endswith('/'):
                            full_pdf_url = base_url + data_url
                        else:
                            # Get the base directory
                            base_dir = '/'.join(base_url.split('/')[:-1])
                            full_pdf_url = base_dir + '/' + data_url
                    else:
                        full_pdf_url = data_url
                    
                    print(f"🎯 Constructed PDF URL: {full_pdf_url}")
                    return full_pdf_url
            
            # Strategy 2: Look for fallback download links
            print(f"🔍 Looking for fallback download links...")
            fallback_links = soup.find_all('a', href=True)
            
            for link in fallback_links:
                href = link.get('href')
                if href and 'printHelper.aspx' in href:
                    link_text = link.get_text(strip=True).lower()
                    
                    # Prefer the primary download link over error links
                    if 'download' in link_text or 'click here to download' in link_text:
                        print(f"✅ Found fallback download link: {href}")
                        
                        # Construct full URL if it's relative
                        if href.startswith('printHelper.aspx'):
                            base_url = self.driver.current_url
                            if base_url.endswith('/'):
                                full_pdf_url = base_url + href
                            else:
                                base_dir = '/'.join(base_url.split('/')[:-1])
                                full_pdf_url = base_dir + '/' + href
                        else:
                            full_pdf_url = href
                        
                        print(f"🎯 Constructed PDF URL from fallback: {full_pdf_url}")
                        return full_pdf_url
            
            # Strategy 3: Check current URL itself
            current_url = self.driver.current_url
            if 'printHelper.aspx' in current_url:
                print(f"✅ Current URL is PDF URL: {current_url}")
                return current_url
            
            # Strategy 4: Check for any URLs containing printHelper in page content
            print(f"🔍 Searching for printHelper URLs in page content...")
            import re
            
            # More comprehensive regex patterns to find printHelper URLs
            patterns = [
                r'printHelper\.aspx\?[^"\'\s<>]*',  # URLs with parameters
                r'data\s*=\s*["\']([^"\']*printHelper\.aspx[^"\']*)["\']',  # object data attributes
                r'href\s*=\s*["\']([^"\']*printHelper\.aspx[^"\']*)["\']',  # href attributes
                r'src\s*=\s*["\']([^"\']*printHelper\.aspx[^"\']*)["\']',   # src attributes
                r'printHelper\.aspx[^"\'\s<>]*'  # Any printHelper URL
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, current_html, re.IGNORECASE)
                if matches:
                    print(f"✅ Found printHelper URLs with pattern '{pattern}': {matches}")
                    
                    for match in matches:
                        # Handle tuples from capturing groups
                        if isinstance(match, tuple):
                            match = match[0] if match[0] else match[1] if len(match) > 1 else match[-1]
                        
                        if match and 'printHelper.aspx' in match:
                            # Prefer URLs with parameters
                            if '?' in match and ('r=' in match or 'err=' in match):
                                if match.startswith('printHelper.aspx'):
                                    base_url = self.driver.current_url
                                    base_dir = '/'.join(base_url.split('/')[:-1])
                                    full_pdf_url = base_dir + '/' + match
                                else:
                                    full_pdf_url = match
                                print(f"🎯 Found PDF URL with parameters: {full_pdf_url}")
                                return full_pdf_url
            
            # Look for any printHelper matches as fallback
            simple_matches = re.findall(r'printHelper\.aspx[^"\'\s<>]*', current_html)
            if simple_matches:
                print(f"✅ Found basic printHelper URLs: {simple_matches}")
                for match in simple_matches:
                    if '?' in match:  # Still prefer URLs with parameters
                        base_url = self.driver.current_url
                        base_dir = '/'.join(base_url.split('/')[:-1])
                        full_pdf_url = base_dir + '/' + match
                        print(f"🎯 Constructed PDF URL from basic match: {full_pdf_url}")
                        return full_pdf_url
            
            # Strategy 5: Check for new windows/tabs
            print(f"🔍 Checking for additional browser windows/tabs...")
            all_windows = self.driver.window_handles
            current_window = self.driver.current_window_handle
            
            print(f"📊 Found {len(all_windows)} total windows")
            
            for window in all_windows:
                if window != current_window:
                    try:
                        print(f"🔄 Switching to window: {window}")
                        self.driver.switch_to.window(window)
                        
                        window_url = self.driver.current_url
                        print(f"📊 Window URL: {window_url}")
                        
                        if 'printHelper.aspx' in window_url:
                            print(f"✅ Found PDF URL in new window: {window_url}")
                            # Don't switch back yet, let the calling function handle it
                            return window_url
                        
                        # Check window content
                        window_html = self.driver.page_source
                        if 'printHelper.aspx' in window_html:
                            print(f"✅ Found printHelper content in new window")
                            # Parse this window's content for PDF URLs
                            window_soup = BeautifulSoup(window_html, 'html.parser')
                            
                            # Look for object tags in this window
                            window_objects = window_soup.find_all('object', {'type': 'application/pdf'})
                            for obj in window_objects:
                                data_url = obj.get('data')
                                if data_url and 'printHelper.aspx' in data_url:
                                    if data_url.startswith('printHelper.aspx'):
                                        base_dir = '/'.join(window_url.split('/')[:-1])
                                        full_pdf_url = base_dir + '/' + data_url
                                    else:
                                        full_pdf_url = data_url
                                    print(f"🎯 Found PDF URL in new window object: {full_pdf_url}")
                                    return full_pdf_url
                    
                    except Exception as e:
                        print(f"⚠️ Error checking window {window}: {e}")
                        continue
                    finally:
                        try:
                            self.driver.switch_to.window(current_window)
                        except:
                            pass
            
            print(f"⚠️ No PDF download URL found with any strategy")
            return ""
            
        except Exception as e:
            print(f"❌ Error extracting PDF download URL: {e}")
            return ""

    def parse_delivery_options_panel(self, soup, row_index):
        """Parse and print the delivery options panel structure"""
        try:
            print(f"🔍 Parsing delivery options panel for row {row_index}...")
            
            # Find the main delivery options panel
            delivery_panel = soup.find('div', class_='deliveryOptionsPanel')
            if not delivery_panel:
                print("⚠️ Delivery options panel not found")
                return None
            
            print(f"✅ Found delivery options panel")
            print(f"📋 Panel attributes: {delivery_panel.attrs}")
            
            # Parse the navigation section (pnlListBar)
            list_bar = delivery_panel.find('div', id='pnlListBar')
            if list_bar:
                print(f"\n📍 Navigation Section (pnlListBar):")
                
                # Get dropdown options
                dropdown = list_bar.find('select', id='ddlItems')
                if dropdown:
                    options = dropdown.find_all('option')
                    print(f"   📊 Found {len(options)} document options:")
                    for i, option in enumerate(options):
                        value = option.get('value', 'N/A')
                        text = option.get_text(strip=True)
                        selected = 'selected' in option.attrs
                        print(f"      Option {i+1}: {text} (value={value}) {'[SELECTED]' if selected else ''}")
                
                # Get navigation buttons
                nav_buttons = list_bar.find_all('input', type='image')
                print(f"   🔘 Navigation buttons:")
                for btn in nav_buttons:
                    btn_id = btn.get('id', 'N/A')
                    title = btn.get('title', 'N/A')
                    onclick = btn.get('onclick', 'N/A')
                    disabled = 'disabled' in btn.attrs
                    print(f"      Button: {title} (id={btn_id}) {'[DISABLED]' if disabled else '[ENABLED]'}")
            
            # Parse the delivery options section (pnlDeliveryOptions)
            delivery_options = delivery_panel.find('div', id='pnlDeliveryOptions')
            if delivery_options:
                print(f"\n📍 Delivery Options Section (pnlDeliveryOptions):")
                
                # Page selection options
                page_radios = delivery_options.find_all('input', {'name': 'rdoPageSel', 'type': 'radio'})
                print(f"   📄 Page selection options:")
                for radio in page_radios:
                    radio_id = radio.get('id', 'N/A')
                    value = radio.get('value', 'N/A')
                    checked = 'checked' in radio.attrs
                    label_text = radio.find_next_sibling(text=True)
                    if label_text:
                        label_text = label_text.strip()
                    print(f"      Radio: {label_text} (id={radio_id}, value={value}) {'[CHECKED]' if checked else ''}")
                
                # Individual page checkboxes
                page_checkboxes = delivery_options.find('table', id='pageList')
                if page_checkboxes:
                    checkboxes = page_checkboxes.find_all('input', type='checkbox')
                    print(f"   ☑️  Individual page checkboxes ({len(checkboxes)} pages):")
                    for cb in checkboxes:
                        cb_id = cb.get('id', 'N/A')
                        value = cb.get('value', 'N/A')
                        label = cb.find_next('label')
                        label_text = label.get_text(strip=True) if label else 'N/A'
                        print(f"      Checkbox: {label_text} (id={cb_id}, page={value})")
                
                # Delivery method options
                delivery_radios = delivery_options.find_all('input', {'name': 'rdoDelivery', 'type': 'radio'})
                print(f"   📤 Delivery method options:")
                for radio in delivery_radios:
                    radio_id = radio.get('id', 'N/A')
                    value = radio.get('value', 'N/A')
                    checked = 'checked' in radio.attrs
                    # Find the span label next to the radio
                    span_label = radio.find_next_sibling('span')
                    label_text = span_label.get_text(strip=True) if span_label else 'N/A'
                    print(f"      Radio: {label_text} (id={radio_id}, value={value}) {'[CHECKED]' if checked else ''}")
                
                # Action buttons section
                print(f"   🔘 Action buttons:")
                
                # Get Image Now button (complex Infragistics structure)
                pnl_print_now = delivery_options.find('div', id='pnlPrintNow')
                if pnl_print_now:
                    btn_process_table = pnl_print_now.find('table', id='btnProcessNow__2')
                    if btn_process_table:
                        btn_process_input = btn_process_table.find('input', id='btnProcessNow')
                        btn_process_span = btn_process_table.find('span', id='btnProcessNow__3')
                        if btn_process_input and btn_process_span:
                            print(f"      ✅ Get Image Now Button:")
                            print(f"         ID: {btn_process_input.get('id')}")
                            print(f"         Value: {btn_process_input.get('value')}")
                            print(f"         Type: {btn_process_input.get('type')}")
                            print(f"         Access Key: {btn_process_input.get('accesskey')}")
                            print(f"         Display Text: {btn_process_span.get_text(strip=True)}")
                
                # Add to Basket button
                btn_basket_table = delivery_options.find('table', id='btnAddBasket__2')
                if btn_basket_table:
                    btn_basket_input = btn_basket_table.find('input', id='btnAddBasket')
                    btn_basket_span = btn_basket_table.find('span', id='btnAddBasket__3')
                    if btn_basket_input and btn_basket_span:
                        print(f"      ✅ Add to Basket Button:")
                        print(f"         ID: {btn_basket_input.get('id')}")
                        print(f"         Value: {btn_basket_input.get('value')}")
                        print(f"         Type: {btn_basket_input.get('type')}")
                        print(f"         Access Key: {btn_basket_input.get('accesskey')}")
                        print(f"         Display Text: {btn_basket_span.get_text(strip=True)}")
                
                # View Basket link
                basket_link = delivery_options.find('a', href='#')
                if basket_link and 'goToBasket' in str(basket_link.get('onclick', '')):
                    print(f"      🛒 View Basket Link:")
                    print(f"         OnClick: {basket_link.get('onclick')}")
                    print(f"         Text: {basket_link.get_text(strip=True)}")
            
            # Parse document summary section
            doc_summary = delivery_panel.find('div', id='pnlDocSummary')
            if doc_summary:
                print(f"\n📍 Document Summary Section (pnlDocSummary):")
                
                # Extract document details
                inst_num = doc_summary.find('span', id='lblInstNum')
                party_name = doc_summary.find('span', id='lblTor')
                assoc_name = doc_summary.find('span', id='lblTee')
                legal_desc = doc_summary.find('span', id='lblLegal')
                
                print(f"   📄 Document Details:")
                print(f"      Instrument Number: {inst_num.get_text(strip=True) if inst_num else 'N/A'}")
                print(f"      Party Name: {party_name.get_text(strip=True) if party_name else 'N/A'}")
                print(f"      Associated Name: {assoc_name.get_text(strip=True) if assoc_name else 'N/A'}")
                print(f"      Legal Description: {legal_desc.get_text(strip=True) if legal_desc else 'N/A'}")
            
            print(f"✅ Completed parsing delivery options panel for row {row_index}")
            return delivery_panel
            
        except Exception as e:
            print(f"❌ Error parsing delivery options panel for row {row_index}: {e}")
            return None

    def find_and_click_print_button(self, row_index, new_tab_soup=None):
        """Find and click the print button to get PDF URL using ASP.NET POST method"""
        try:
            print(f"🔍 Looking for print button in new tab for row {row_index}...")
            
            # Wait for page to fully load with dynamic content
            print(f"⏳ Waiting for page to load with dynamic content...")
            time.sleep(5)  # Initial wait
            
            # Try to trigger content loading by interacting with the page
            try:
                print(f"🔄 Trying to trigger content loading...")
                # Scroll the page to trigger any lazy loading
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(2)
                self.driver.execute_script("window.scrollTo(0, 0);")
                time.sleep(2)
                
                # Try to click anywhere on the page to trigger focus events
                self.driver.execute_script("document.body.click();")
                time.sleep(2)
                
                # Try to trigger resize event
                self.driver.execute_script("window.dispatchEvent(new Event('resize'));")
                time.sleep(2)
                
                # Try to trigger load event
                self.driver.execute_script("window.dispatchEvent(new Event('load'));")
                time.sleep(5)
                
                print(f"✅ Page interaction completed")
                
            except Exception as e:
                print(f"⚠️ Page interaction failed: {e}")
            
            # Wait much longer for JavaScript to load the button
            print(f"⏳ Waiting additional 15 seconds for JavaScript to fully load...")
            time.sleep(15)
            
            # Check if the page has loaded more content
            try:
                current_url = self.driver.current_url
                print(f"🔍 Current URL after waiting: {current_url}")
                
                # Check if the page title has changed or if more content has loaded
                page_source = self.driver.page_source
                print(f"🔍 Page source length after waiting: {len(page_source)} characters")
                
                # Look for signs that dynamic content has loaded
                if "pnlSidebar" in page_source:
                    print("✅ Found pnlSidebar in page source - dynamic content loaded!")
                elif "btnProcessNow" in page_source:
                    print("✅ Found btnProcessNow in page source - dynamic content loaded!")
                elif "Get Image" in page_source:
                    print("✅ Found 'Get Image' text in page source - dynamic content loaded!")
                else:
                    print("⚠️ No signs of dynamic content loaded yet, waiting more...")
                    time.sleep(15)  # Wait even longer
                    
                    # Check again after additional wait
                    page_source_2 = self.driver.page_source
                    print(f"🔍 Page source length after additional wait: {len(page_source_2)} characters")
                    
                    if len(page_source_2) > len(page_source):
                        print("✅ Page content has grown - dynamic content is loading!")
                    else:
                        print("⚠️ Page content hasn't changed - trying immediate button search...")
                    
            except Exception as e:
                print(f"⚠️ Error checking page content: {e}")
            
            # Check for iframes that might contain the content
            try:
                print(f"🔍 Checking for iframes that might contain the delivery options...")
                iframes = self.driver.find_elements(By.TAG_NAME, 'iframe')
                print(f"🔍 Found {len(iframes)} iframes")
                
                for i, iframe in enumerate(iframes):
                    try:
                        iframe_src = iframe.get_attribute('src') or 'No src'
                        print(f"   Iframe {i+1}: {iframe_src}")
                        
                        # Try to switch to this iframe and look for content
                        print(f"   🔄 Switching to iframe {i+1}...")
                        self.driver.switch_to.frame(iframe)
                        
                        # Check content inside iframe
                        iframe_html = self.driver.page_source
                        print(f"   📊 Iframe content length: {len(iframe_html)} characters")
                        
                        # Look for delivery options inside iframe
                        if 'deliveryOptionsPanel' in iframe_html or 'Get Image' in iframe_html or 'btnProcessNow' in iframe_html or len(iframe_html) > 10000:
                            print(f"   ✅ Found delivery options content in iframe {i+1}! (Length: {len(iframe_html)} chars)")
                            
                            # Parse the iframe content to understand its structure
                            iframe_soup = BeautifulSoup(iframe_html, 'html.parser')
                            
                            # Look for the "Get Image Now" button specifically
                            get_image_buttons = iframe_soup.find_all('input', {'value': lambda x: x and 'Get Image' in x})
                            if not get_image_buttons:
                                get_image_buttons = iframe_soup.find_all('input', {'id': lambda x: x and 'btnProcessNow' in x})
                            
                            print(f"   📊 Found {len(get_image_buttons)} potential 'Get Image' buttons in iframe")
                            
                            # Try to find and click button inside iframe
                            button_found = self.find_and_click_get_image_button_in_iframe(f"{row_index}_iframe_{i+1}")
                            if button_found:
                                # Switch back to main content
                                self.driver.switch_to.default_content()
                                return button_found
                        else:
                            print(f"   ⚠️ No delivery options found in iframe {i+1} (Length: {len(iframe_html)} chars)")
                        
                        # Switch back to main content
                        self.driver.switch_to.default_content()
                        
                    except Exception as e:
                        print(f"   ⚠️ Error processing iframe {i+1}: {e}")
                        # Make sure we're back to main content
                        try:
                            self.driver.switch_to.default_content()
                        except:
                            pass
                        continue
                        
            except Exception as e:
                print(f"⚠️ Error checking iframes: {e}")
            
            # Try to find and click "Get Image Now" button immediately
            print(f"🔍 Searching for 'Get Image' button with multiple strategies...")
            button_found = self.find_and_click_get_image_button(row_index)
            
            if button_found:
                return button_found
            
            # Check if browser is still alive
            try:
                current_url = self.driver.current_url
                print(f"🔍 New tab URL: {current_url}")
            except Exception as e:
                print(f"⚠️ Browser window closed during new tab processing: {e}")
                return ""
            
            # Use simple direct click on the button
            print(f"🔍 Using direct click on btnProcessNow button...")
            try:
                # Wait for the button to be present and clickable
                from selenium.webdriver.support.ui import WebDriverWait
                from selenium.webdriver.support import expected_conditions as EC
                
                print(f"🔍 Waiting for btnProcessNow button to be clickable...")
                wait = WebDriverWait(self.driver, 30)
                button = wait.until(EC.element_to_be_clickable((By.ID, "btnProcessNow")))
                
                if button:
                    print(f"✅ Found btnProcessNow button!")
                    print(f"   Button ID: {button.get_attribute('id')}")
                    print(f"   Button value: {button.get_attribute('value')}")
                    print(f"   Button type: {button.get_attribute('type')}")
                    print(f"   Button displayed: {button.is_displayed()}")
                    print(f"   Button enabled: {button.is_enabled()}")
                    
                    # Click the button
                    print(f"🖱️ Clicking btnProcessNow button...")
                    button.click()
                    print(f"✅ Button clicked successfully!")
                    
                    # Wait for the response/redirect
                    print(f"⏳ Waiting 10 seconds for response...")
                    time.sleep(10)
                    
                    # Get the final URL
                    final_url = self.driver.current_url
                    print(f"📄 Final URL after click: {final_url}")
                    
                    # Check if it's a valid PDF/Image URL
                    if final_url and ('.pdf' in final_url.lower() or 'pdf' in final_url.lower() or 'image' in final_url.lower() or 'document' in final_url.lower() or 'printHelper.aspx' in final_url.lower()):
                        print(f"✅ Valid PDF/Image URL found: {final_url}")
                        return final_url
                    else:
                        print(f"⚠️ URL doesn't appear to be a PDF/Image URL: {final_url}")
                        # Check if we got redirected to LTViewer.aspx (which is expected)
                        if 'LTViewer.aspx' in final_url:
                            print(f"✅ Got redirected to LTViewer.aspx, waiting for PDF generation...")
                            # Wait a bit more for the PDF to be generated
                            time.sleep(5)
                            final_url_2 = self.driver.current_url
                            print(f"📄 Final URL after additional wait: {final_url_2}")
                            if 'printHelper.aspx' in final_url_2.lower():
                                print(f"✅ PDF URL generated: {final_url_2}")
                                return final_url_2
                        return final_url
                else:
                    print(f"⚠️ btnProcessNow button not found")
                    return ""
                        
            except Exception as e:
                print(f"⚠️ Direct click method failed: {e}")
                print(f"🔄 Trying JavaScript click approach...")
                
                # Try JavaScript click as fallback
                try:
                    print(f"🖱️ Trying JavaScript click on btnProcessNow...")
                    self.driver.execute_script("document.getElementById('btnProcessNow').click();")
                    print(f"✅ JavaScript click executed!")
                    
                    # Wait for the response/redirect
                    print(f"⏳ Waiting 10 seconds for response...")
                    time.sleep(10)
                    
                    # Get the final URL
                    final_url = self.driver.current_url
                    print(f"📄 Final URL after JavaScript click: {final_url}")
                    
                    # Check if it's a valid PDF/Image URL
                    if final_url and ('.pdf' in final_url.lower() or 'pdf' in final_url.lower() or 'image' in final_url.lower() or 'document' in final_url.lower() or 'printHelper.aspx' in final_url.lower()):
                        print(f"✅ Valid PDF/Image URL found: {final_url}")
                        return final_url
                    else:
                        print(f"⚠️ URL doesn't appear to be a PDF/Image URL: {final_url}")
                        # Check if we got redirected to LTViewer.aspx (which is expected)
                        if 'LTViewer.aspx' in final_url:
                            print(f"✅ Got redirected to LTViewer.aspx, waiting for PDF generation...")
                            # Wait a bit more for the PDF to be generated
                            time.sleep(5)
                            final_url_2 = self.driver.current_url
                            print(f"📄 Final URL after additional wait: {final_url_2}")
                            if 'printHelper.aspx' in final_url_2.lower():
                                print(f"✅ PDF URL generated: {final_url_2}")
                                return final_url_2
                        return final_url
                        
                except Exception as e2:
                    print(f"⚠️ JavaScript click also failed: {e2}")
                    return ""
            
            # Use provided soup or get new page source
            if new_tab_soup:
                popup_soup = new_tab_soup
                popup_html = str(new_tab_soup)  # Convert soup to string for length calculation
                print(f"✅ Using provided soup for new tab analysis")
            else:
                popup_html = self.driver.page_source
                popup_soup = BeautifulSoup(popup_html, 'html.parser')
                print(f"✅ Got new page source for new tab analysis")
            
            # Parse and display the complete delivery options panel structure
            print(f"\n{'='*80}")
            print(f"🔍 DETAILED POPUP WINDOW ANALYSIS FOR ROW {row_index}")
            print(f"{'='*80}")
            self.parse_delivery_options_panel(popup_soup, row_index)
            print(f"{'='*80}\n")
            
            # Debug: Find all possible buttons and interactive elements
            print(f"🔍 DEBUGGING: Analyzing all buttons and interactive elements in new tab...")
            buttons = []

            # 1. Normal <input type="submit">
            for btn in popup_soup.find_all("input", {"type": "submit"}):
                buttons.append({
                    "type": "submit",
                    "name": btn.get("name"),
                    "value": btn.get("value")
                })

            # 2. Normal <button>
            for btn in popup_soup.find_all("button"):
                buttons.append({
                    "type": "button",
                    "text": btn.get_text(strip=True),
                    "name": btn.get("name")
                })

            # 3. <a> tags with javascript:__doPostBack
            for a in popup_soup.find_all("a", href=True):
                if "__doPostBack" in a["href"]:
                    match = re.search(r"__doPostBack\('([^']*)','([^']*)'\)", a["href"])
                    if match:
                        buttons.append({
                            "type": "postback",
                            "target": match.group(1),
                            "argument": match.group(2),
                            "text": a.get_text(strip=True)
                        })

            # 4. Any element with onclick containing __doPostBack
            for el in popup_soup.find_all(onclick=True):
                if "__doPostBack" in el["onclick"]:
                    match = re.search(r"__doPostBack\('([^']*)','([^']*)'\)", el["onclick"])
                    if match:
                        buttons.append({
                            "type": "postback",
                            "target": match.group(1),
                            "argument": match.group(2),
                            "text": el.get_text(strip=True)
                        })

            print("🔍 Found buttons/links:")
            for b in buttons:
                print(f"  {b}")
            
            # Also check for any input elements with different types
            print(f"🔍 DEBUGGING: All input elements found:")
            for inp in popup_soup.find_all("input"):
                print(f"  Input: type={inp.get('type')}, name={inp.get('name')}, value={inp.get('value')}, id={inp.get('id')}")
            
            # Check for any elements with "Get" or "Image" in text or attributes
            print(f"🔍 DEBUGGING: Elements containing 'Get' or 'Image':")
            for el in popup_soup.find_all(text=re.compile(r'Get|Image', re.I)):
                parent = el.parent
                if parent:
                    print(f"  Text element: '{el.strip()}' in {parent.name} with attributes: {parent.attrs}")
            
            # Check for any elements with onclick attributes
            print(f"🔍 DEBUGGING: Elements with onclick attributes:")
            for el in popup_soup.find_all(onclick=True):
                print(f"  {el.name}: onclick='{el.get('onclick')}'")
            
            # Debug: Print some data from the new tab
            print(f"🔍 New tab HTML length: {len(popup_html)} characters")
            print(f"🔍 New tab title: {self.driver.title}")
            print(f"🔍 Current URL: {self.driver.current_url}")
            
            # Debug: Print first 1000 characters of popup HTML
            print(f"🔍 First 1000 chars of popup HTML:")
            print(popup_html[:1000])
            print("=" * 50)
            
            # Check specifically for pnlSidebar
            pnl_sidebar = popup_soup.find('div', {'id': 'pnlSidebar'})
            if pnl_sidebar:
                print("✅ Found pnlSidebar div in popup!")
                
                # Check for pnlPrintNow within pnlSidebar
                pnl_print_now = pnl_sidebar.find('div', {'id': 'pnlPrintNow'})
                if pnl_print_now:
                    print("✅ Found pnlPrintNow div within pnlSidebar!")
                    
                    # Look for the specific button structure
                    btn_table = pnl_print_now.find('table', {'id': 'btnProcessNow__2'})
                    if btn_table:
                        print("✅ Found btnProcessNow__2 table!")
                        
                        # Look for the actual input button
                        input_btn = btn_table.find('input', {'id': 'btnProcessNow'})
                        if input_btn:
                            print("✅ Found btnProcessNow input button!")
                            print(f"  Button type: {input_btn.get('type')}")
                            print(f"  Button value: {input_btn.get('value')}")
                            print(f"  Button name: {input_btn.get('name')}")
                            print(f"  Button accesskey: {input_btn.get('accesskey')}")
                        else:
                            print("⚠️ btnProcessNow input button not found in table")
                    else:
                        print("⚠️ btnProcessNow__2 table not found")
                else:
                    print("⚠️ pnlPrintNow div not found in pnlSidebar")
            else:
                print("⚠️ pnlSidebar div not found in popup")
            
            # Print all buttons and inputs in the popup
            buttons = popup_soup.find_all(['button', 'input'])
            print(f"🔍 Found {len(buttons)} buttons/inputs in popup:")
            for i, btn in enumerate(buttons[:10]):  # Show first 10
                btn_type = btn.get('type', 'N/A')
                btn_id = btn.get('id', 'N/A')
                btn_value = btn.get('value', 'N/A')
                btn_text = btn.get_text(strip=True)[:50]  # First 50 chars
                print(f"  Button {i}: type={btn_type}, id={btn_id}, value={btn_value}, text='{btn_text}'")
            
            # Print all divs with specific IDs
            print_divs = popup_soup.find_all('div', id=lambda x: x and 'print' in x.lower())
            print(f"🔍 Found {len(print_divs)} divs with 'print' in ID:")
            for div in print_divs:
                print(f"  Div ID: {div.get('id')}, classes: {div.get('class')}")
            
            # Print all elements with btnProcessNow
            process_elements = popup_soup.find_all(attrs={'id': lambda x: x and 'btnProcessNow' in x})
            print(f"🔍 Found {len(process_elements)} elements with 'btnProcessNow' in ID:")
            for elem in process_elements:
                print(f"  Element: {elem.name}, ID: {elem.get('id')}, type: {elem.get('type')}, value: {elem.get('value')}")
            
            # Check specifically for pnlSidebar div
            pnl_sidebar_div = popup_soup.find('div', {'id': 'pnlSidebar'})
            if pnl_sidebar_div:
                print(f"✅ Found pnlSidebar div!")
                # Check for pnlPrintNow within pnlSidebar
                pnl_print_div = pnl_sidebar_div.find('div', {'id': 'pnlPrintNow'})
                if pnl_print_div:
                    print(f"✅ Found pnlPrintNow div within pnlSidebar!")
                    inputs_in_pnl = pnl_print_div.find_all('input')
                    print(f"🔍 Found {len(inputs_in_pnl)} inputs in pnlPrintNow div:")
                    for inp in inputs_in_pnl:
                        print(f"  Input: type={inp.get('type')}, id={inp.get('id')}, name={inp.get('name')}, value={inp.get('value')}")
                else:
                    print(f"⚠️ pnlPrintNow div not found within pnlSidebar")
            else:
                print(f"⚠️ pnlSidebar div not found")
            
            # Also check for pnlPrintNow div directly
            pnl_print_div = popup_soup.find('div', {'id': 'pnlPrintNow'})
            if pnl_print_div:
                print(f"✅ Found pnlPrintNow div directly!")
                inputs_in_pnl = pnl_print_div.find_all('input')
                print(f"🔍 Found {len(inputs_in_pnl)} inputs in pnlPrintNow div:")
                for inp in inputs_in_pnl:
                    print(f"  Input: type={inp.get('type')}, id={inp.get('id')}, name={inp.get('name')}, value={inp.get('value')}")
            else:
                print(f"⚠️ pnlPrintNow div not found directly")
            
                # Look for the specific print button using the actual page structure
                print_selectors = [
                    # Basic button selectors
                    'input[value="Get Image Now"]',
                    'input[type="button"][value="Get Image Now"]',
                    'button:contains("Get Image Now")',
                    'input[type="submit"][value="Get Image Now"]',
                    # Look for buttons in the right sidebar area
                    'div:contains("Get a copy") input[value="Get Image Now"]',
                    'div:contains("Get a copy") input[type="button"]',
                    'div:contains("Get a copy") button',
                    # Look for any button with "Get Image" text
                    'input[value*="Get Image"]',
                    'button:contains("Get Image")',
                    'input[type="button"][value*="Get Image"]',
                    # Look for buttons near the copy options
                    'input[value*="Get"]',
                    'button:contains("Get")',
                    # Generic button selectors
                    'input[type="button"]',
                    'button',
                    'input[type="submit"]'
                ]
            
            print_element = None
            for selector in print_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    print(f"🔍 Selector '{selector}' found {len(elements)} elements")
                    for i, element in enumerate(elements):
                        try:
                            is_displayed = element.is_displayed()
                            is_enabled = element.is_enabled()
                            element_text = element.get_attribute('value') or element.text
                            print(f"  Element {i}: displayed={is_displayed}, enabled={is_enabled}, text='{element_text}'")
                            
                            if is_displayed and is_enabled:
                                print_element = element
                                print(f"✅ Found clickable print element with selector: {selector}")
                                break
                        except Exception as e:
                            print(f"  Element {i}: Error checking element - {e}")
                            continue
                    if print_element:
                        break
                except Exception as e:
                    print(f"🔍 Selector '{selector}' failed: {e}")
                    continue
            
            # If Selenium selectors don't work, try finding by BeautifulSoup and then clicking
            if not print_element:
                print(f"🔄 Trying BeautifulSoup approach for row {row_index}...")
                
                # Look for the button using BeautifulSoup with the complete HTML structure
                button_candidates = [
                    popup_soup.find('input', {'id': 'btnProcessNow'}),
                    popup_soup.find('div', {'id': 'pnlPrintNow'}).find('input', {'id': 'btnProcessNow'}) if popup_soup.find('div', {'id': 'pnlPrintNow'}) else None,
                    popup_soup.find('div', {'id': 'pnlPrintNow'}).find('input', {'type': 'button', 'value': 'Get Image Now'}) if popup_soup.find('div', {'id': 'pnlPrintNow'}) else None,
                    popup_soup.find('div', {'id': 'pnlPrintNow'}).find('input', {'type': 'button'}) if popup_soup.find('div', {'id': 'pnlPrintNow'}) else None,
                    popup_soup.find('table', {'id': 'btnProcessNow__2'}).find('input', {'id': 'btnProcessNow'}) if popup_soup.find('table', {'id': 'btnProcessNow__2'}) else None,
                    popup_soup.find('table', {'id': 'btnProcessNow__1'}).find('input', {'id': 'btnProcessNow'}) if popup_soup.find('table', {'id': 'btnProcessNow__1'}) else None,
                    popup_soup.find('td', {'id': 'btnProcessNow__5'}).find('input', {'id': 'btnProcessNow'}) if popup_soup.find('td', {'id': 'btnProcessNow__5'}) else None,
                    popup_soup.find('input', {'type': 'button', 'value': 'Get Image Now'}),
                    popup_soup.find('input', {'type': 'button', 'value': lambda x: x and 'Get' in x}),
                    popup_soup.find('input', {'name': 'btnProcessNow'}),
                    popup_soup.find('input', {'accesskey': 'N'}),
                    # Look for the button in the delivery options panel
                    popup_soup.find('div', {'class': 'deliveryOptionsPanel'}).find('input', {'id': 'btnProcessNow'}) if popup_soup.find('div', {'class': 'deliveryOptionsPanel'}) else None,
                    popup_soup.find('div', {'id': 'pnlDeliveryOptions'}).find('input', {'id': 'btnProcessNow'}) if popup_soup.find('div', {'id': 'pnlDeliveryOptions'}) else None,
                ]
                
                for candidate in button_candidates:
                    if candidate:
                        print(f"✅ Found button candidate: {candidate.name} with id={candidate.get('id')}")
                        # Try to find the element using Selenium
                        try:
                            if candidate.get('id'):
                                print_element = self.driver.find_element(By.ID, candidate.get('id'))
                                break
                        except Exception:
                            continue
            
            # If still no element found, try JavaScript approach
            if not print_element:
                print(f"🔄 Trying JavaScript approach for row {row_index}...")
                try:
                    # Try to click using JavaScript with the actual page structure
                    js_click_scripts = [
                        # Target the specific button structure
                        "document.getElementById('btnProcessNow').click();",
                        "document.querySelector('input[id=\"btnProcessNow\"]').click();",
                        "document.querySelector('input[value=\"Get Image Now\"]').click();",
                        "document.querySelector('input[type=\"button\"][value=\"Get Image Now\"]').click();",
                        # Look for buttons in the pnlPrintNow div
                        "var pnlDiv = document.getElementById('pnlPrintNow'); if(pnlDiv) pnlDiv.querySelector('input[id=\"btnProcessNow\"]').click();",
                        "var pnlDiv = document.getElementById('pnlPrintNow'); if(pnlDiv) pnlDiv.querySelector('input[value=\"Get Image Now\"]').click();",
                        # Look for buttons in the delivery options panel
                        "var deliveryDiv = document.querySelector('.deliveryOptionsPanel'); if(deliveryDiv) deliveryDiv.querySelector('input[id=\"btnProcessNow\"]').click();",
                        "var deliveryDiv = document.querySelector('.deliveryOptionsPanel'); if(deliveryDiv) deliveryDiv.querySelector('input[value=\"Get Image Now\"]').click();",
                        # Look for buttons in the specific table structure
                        "var table = document.getElementById('btnProcessNow__2'); if(table) table.querySelector('input[id=\"btnProcessNow\"]').click();",
                        "var table = document.getElementById('btnProcessNow__1'); if(table) table.querySelector('input[id=\"btnProcessNow\"]').click();",
                        "var td = document.getElementById('btnProcessNow__5'); if(td) td.querySelector('input[id=\"btnProcessNow\"]').click();",
                        # Look for any button with "Get Image" text
                        "var btn = document.querySelector('input[value*=\"Get Image\"]'); if(btn) btn.click();",
                        "var btn = document.querySelector('input[type=\"button\"][value*=\"Get Image\"]'); if(btn) btn.click();",
                        # Look for buttons near the copy options
                        "var btn = document.querySelector('input[value*=\"Get\"]'); if(btn) btn.click();",
                        # Generic button selectors
                        "var btn = document.querySelector('input[type=\"button\"]'); if(btn) btn.click();",
                        "var btn = document.querySelector('button'); if(btn) btn.click();",
                        "var btn = document.querySelector('input[type=\"submit\"]'); if(btn) btn.click();"
                    ]
                    
                    for script in js_click_scripts:
                        try:
                            print(f"🔍 Trying JavaScript: {script}")
                            self.driver.execute_script(script)
                            print(f"✅ JavaScript click executed successfully")
                            # Wait a bit to see if it worked
                            time.sleep(3)
                            break
                        except Exception as e:
                            print(f"⚠️ JavaScript failed: {e}")
                            continue
                except Exception as e:
                    print(f"⚠️ JavaScript approach failed: {e}")
            
            # If we still haven't found a clickable element, try a more aggressive approach
            if not print_element:
                print(f"🔄 Trying aggressive approach for row {row_index}...")
                try:
                    # Try to find any clickable element with "Get" in the text
                    all_buttons = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Get') or contains(@value, 'Get')]")
                    print(f"🔍 Found {len(all_buttons)} elements with 'Get' in text/value")
                    
                    for btn in all_buttons:
                        try:
                            if btn.is_displayed() and btn.is_enabled():
                                print(f"✅ Found clickable element: {btn.tag_name} with text='{btn.text}' value='{btn.get_attribute('value')}'")
                                btn.click()
                                print(f"✅ Clicked element successfully")
                                time.sleep(3)
                                break
                        except Exception as e:
                            print(f"⚠️ Error clicking element: {e}")
                            continue
                except Exception as e:
                    print(f"⚠️ Aggressive approach failed: {e}")
            
            # Click the print button (either regular click or JavaScript was already executed)
            if print_element:
                print(f"🖱️ Clicking print button for row {row_index}...")
                try:
                    print_element.click()
                    print(f"✅ Regular click successful")
                except Exception as e:
                    print(f"⚠️ Regular click failed: {e}, trying JavaScript...")
                    try:
                        self.driver.execute_script("arguments[0].click();", print_element)
                        print(f"✅ JavaScript click successful")
                    except Exception as e2:
                        print(f"⚠️ JavaScript click also failed: {e2}")
                        return ""
            else:
                print(f"⚠️ Row {row_index}: No clickable element found, but JavaScript might have been executed")
            
            # Wait for redirect to PDF
            print(f"⏳ Waiting 10 seconds for PDF redirect...")
            time.sleep(10)
            
            # Get the final PDF URL and capture all possible links
            final_url = self.driver.current_url
            print(f"📄 Final URL for row {row_index}: {final_url}")
            
            # Capture all links on the page
            all_links = []
            try:
                links = self.driver.find_elements(By.TAG_NAME, 'a')
                for link in links:
                    href = link.get_attribute('href')
                    if href:
                        all_links.append(href)
                        print(f"🔗 Found link: {href}")
            except Exception as e:
                print(f"⚠️ Error getting links: {e}")
            
            # Check if current URL is a PDF/Image URL
            if final_url and ('.pdf' in final_url.lower() or 'pdf' in final_url.lower() or 'image' in final_url.lower() or 'document' in final_url.lower()):
                print(f"✅ Valid PDF/Image URL found: {final_url}")
                return final_url
            
            # Check for PDF in iframes
            try:
                iframes = self.driver.find_elements(By.TAG_NAME, 'iframe')
                for iframe in iframes:
                    iframe_src = iframe.get_attribute('src')
                    if iframe_src and ('.pdf' in iframe_src.lower() or 'pdf' in iframe_src.lower() or 'image' in iframe_src.lower()):
                        print(f"📄 PDF iframe URL for row {row_index}: {iframe_src}")
                        return iframe_src
            except Exception as e:
                print(f"⚠️ Error checking iframes: {e}")
            
            # Check all links for PDF/Image URLs
            for link in all_links:
                if link and ('.pdf' in link.lower() or 'pdf' in link.lower() or 'image' in link.lower() or 'document' in link.lower()):
                    print(f"📄 PDF link found: {link}")
                    return link
            
            # Check for any redirects or new windows
            try:
                all_windows = self.driver.window_handles
                if len(all_windows) > 1:
                    print(f"🔍 Found {len(all_windows)} windows, checking for PDF URLs...")
                    for window in all_windows:
                        if window != self.driver.current_window_handle:
                            self.driver.switch_to.window(window)
                            window_url = self.driver.current_url
                            print(f"🔍 Window URL: {window_url}")
                            if window_url and ('.pdf' in window_url.lower() or 'pdf' in window_url.lower() or 'image' in window_url.lower()):
                                print(f"✅ PDF URL found in new window: {window_url}")
                                return window_url
                    # Switch back to original window
                    self.driver.switch_to.window(self.driver.current_window_handle)
            except Exception as e:
                print(f"⚠️ Error checking windows: {e}")
            
            print(f"⚠️ Row {row_index}: No clear PDF URL found, returning current URL: {final_url}")
            return final_url if final_url else ""
            
        except Exception as e:
            print(f"⚠️ Row {row_index}: Error finding print button: {e}")
            return ""

    def initialize_json_file(self, headers: list):
        """Initialize the main JSON file for pagination"""
        try:
            import json
            from datetime import datetime
            
            # Create results directory
            results_dir = 'meckrmod_scraper_output'
            os.makedirs(results_dir, exist_ok=True)
            
            # Create filename
            filename = f"meckrmod_search_results_PAGINATED_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            file_path = os.path.join(results_dir, filename)
            
            # Initialize JSON structure
            initial_data = {
                "extraction_info": {
                    "source_url": self.driver.current_url if hasattr(self, 'driver') and self.driver else "Unknown",
                    "extraction_started_at": datetime.now().isoformat(),
                    "total_records": 0,
                    "total_pages": 0,
                    "headers": headers
                },
                "search_results": []
            }
            
            # Write initial file
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(initial_data, f, indent=2, ensure_ascii=False)
            
            print(f"📄 Initialized paginated JSON file: {file_path}")
            return file_path
            
        except Exception as e:
            print(f"❌ Error initializing JSON file: {e}")
            return None

    def append_to_json_file(self, file_path: str, page_data: list, page_number: int):
        """Append page data to the main JSON file"""
        try:
            import json
            
            if not file_path or not os.path.exists(file_path):
                print(f"⚠️ JSON file not found: {file_path}")
                return
            
            # Read current data
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Append new data
            data["search_results"].extend(page_data)
            data["extraction_info"]["total_records"] = len(data["search_results"])
            data["extraction_info"]["total_pages"] = page_number
            data["extraction_info"]["last_updated_at"] = datetime.now().isoformat()
            
            # Write updated data back
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            print(f"📝 Appended {len(page_data)} records from page {page_number} to JSON file")
            
        except Exception as e:
            print(f"❌ Error appending to JSON file: {e}")

    def finalize_json_file(self, file_path: str, all_data: list, total_pages: int):
        """Finalize the JSON file with complete data"""
        try:
            import json
            from datetime import datetime
            
            if not file_path or not os.path.exists(file_path):
                print(f"⚠️ JSON file not found: {file_path}")
                return
            
            # Read current data
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Update final information
            data["extraction_info"]["total_records"] = len(all_data)
            data["extraction_info"]["total_pages"] = total_pages
            data["extraction_info"]["extraction_completed_at"] = datetime.now().isoformat()
            data["extraction_info"]["final_status"] = "completed"
            
            # Write final data
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            print(f"✅ Finalized JSON file with {len(all_data)} total records from {total_pages} pages")
            print(f"📄 Final file: {file_path}")
            
        except Exception as e:
            print(f"❌ Error finalizing JSON file: {e}")

    def test_popup_parser(self, sample_html: str):
        """Test the popup parser with sample HTML"""
        try:
            print("🧪 Testing popup parser with sample HTML...")
            soup = BeautifulSoup(sample_html, 'html.parser')
            self.parse_delivery_options_panel(soup, "TEST")
        except Exception as e:
            print(f"❌ Error testing popup parser: {e}")

    def save_search_results(self, data: list, headers: list, page_number=None):
        """Save extracted search results to JSON file."""
        try:
            import json
            from datetime import datetime
            
            # Create results directory
            results_dir = 'meckrmod_scraper_output'
            os.makedirs(results_dir, exist_ok=True)
            
            # Prepare data structure
            output_data = {
                "extraction_info": {
                    "source_url": self.driver.current_url if hasattr(self, 'driver') and self.driver else "Unknown",
                    "extracted_at": datetime.now().isoformat(),
                    "total_records": len(data),
                    "page_number": page_number
                },
                "search_results": data
            }
            
            # Create filename based on page number
            if page_number == "all_pages":
                filename = f"meckrmod_search_results_ALL_PAGES_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            elif page_number:
                filename = f"meckrmod_search_results_PAGE_{page_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            else:
                filename = f"meckrmod_search_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            
            # Save to file
            output_file = os.path.join(results_dir, filename)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, indent=2, ensure_ascii=False)
            
            if page_number == "all_pages":
                print(f"💾 All pages combined results saved to: {output_file}")
            elif page_number:
                print(f"💾 Page {page_number} results saved to: {output_file}")
            else:
                print(f"💾 Search results saved to: {output_file}")
            
            print(f"💾 Successfully extracted and saved {len(data)} records")
            
            # Print sample of first record for verification
            if data:
                print(f"📋 Sample record structure:")
                print(json.dumps(data[0], indent=2))
            
        except Exception as e:
            print(f"❌ Error saving search results: {e}")
            logger.error(f"Error saving search results: {e}")

    def run(self) -> None:
        """Main execution method."""
        try:
            print("=" * 80)
            print("MECKLENBURG COUNTY REGISTER OF DEEDS SCRAPER")
            print("=" * 80)
            print(f"Target URL: {self.target_url}")
            print(f"Visit Duration: {self.visit_duration} seconds")
            print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"Working Directory: {os.getcwd()}")
            print("=" * 80)
            print()
            
            # Setup driver
            self.driver = self.setup_undetectable_driver()
            if not self.driver:
                print("❌ Failed to start Chrome WebDriver.")
                return
            
            # Visit website
            self.visit_website()
            
            print("\n✅ Scraping completed successfully.")
            
        except Exception as e:
            logger.error(f'Unexpected error in main execution: {e}')
            print(f"❌ Unexpected error: {e}")
        finally:
            try:
                if self.driver:
                    self.driver.quit()
            except Exception:
                pass


def main() -> None:
    """Main entry point."""
    scraper = MeckrmodScraper()
    scraper.run()


if __name__ == '__main__':
    main()
