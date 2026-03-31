from selenium.webdriver.common.by import By
import os
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from time import sleep
from datetime import datetime
import os
import subprocess
import time

# Try to import webdriver-manager as fallback
try:
    from webdriver_manager.firefox import GeckoDriverManager  # type: ignore
    WEBDRIVER_MANAGER_AVAILABLE = True
except ImportError:
    WEBDRIVER_MANAGER_AVAILABLE = False

class URLs:
    MERLON_URL = "https://iad.merlon.amazon.dev/account/aws/237576400719/sdo#attributes"
    WIKI_URL = "https://wiki.labcollab.net/confluence/pages/viewpage.action?pageId=3158901811"
    DRIVE_URL = "https://drive.corp.amazon.com/folders/kggoffar@/LBCA/DHS"
    newDHS = "https://drive.corp.amazon.com/folders/kggoffar@/LBCA/DHS"
    GB = "https://us-west-1.console.aws.amazon.com/s3/object/auto-sdk-pipeline-output-artifacts?region=us-west-1&bucketType=general&prefix=LanguageModelPackages/main/BMW/Android/Lite/en_GB/latest/lmapp-en_GB-main-BMW-signed.apk"
    Testapps = "https://us-west-1.console.aws.amazon.com/s3/object/auto-sdk-pipeline-output-artifacts?region=us-west-1&bucketType=general&prefix=supplemental/MET/feature/aca2app/install_apks_signed.zip"
    Alexaplus = "https://us-west-1.console.aws.amazon.com/s3/buckets/auto-sdk-pipeline-output-artifacts?region=us-west-1&bucketType=general&prefix=Nightly-CI%2Fmain%2FACA_2_0%2FAlexa%2Flatest%2Farmv8%2F&showversions=false&tab=objects"
    US = "https://us-west-1.console.aws.amazon.com/s3/object/auto-sdk-pipeline-output-artifacts?region=us-west-1&bucketType=general&prefix=LanguageModelPackages/main/BMW/Android/Lite/en_US/latest/lmapp-en_US-main-BMW-signed.apk"
    CA = "https://us-west-1.console.aws.amazon.com/s3/object/auto-sdk-pipeline-output-artifacts?region=us-west-1&bucketType=general&prefix=LanguageModelPackages/main/BMW/Android/Lite/en_CA/latest/lmapp-en_CA-main-BMW-signed.apk"
    BMW = "https://us-west-1.console.aws.amazon.com/s3/buckets/auto-sdk-pipeline-output-artifacts?region=us-west-1&bucketType=general&prefix=Nightly-CI%2Fmain%2FACA_2_0%2FBMW%2Flatest%2Farmv8%2F&showversions=false&tab=objects"
    newDHS = "https://drive.corp.amazon.com/documents/kushalll@/BMW%20logs/DHS/device-hosted-reference-skill-service-release-enforced-signed-event-09-10.apk"

class Credentials:
    USERNAME = os.getlogin()

def get_mwinit_cookie():
    """Fetch Midway authentication cookie from local storage"""
    midway_config_dir = os.path.join(os.path.expanduser("~"), ".midway")
    cookie_file = os.path.join(midway_config_dir, "cookie")
    
    if not os.path.exists(cookie_file):
        raise FileNotFoundError("Midway cookie file not found. Run 'mwinit' first.")
    
    session_token = None
    expires = None
    username = None
    
    with open(cookie_file, "r") as keyfile:
        for line in keyfile:
            fields = line.split()
            if len(fields) >= 7:
                if fields[0] == "#HttpOnly_midway-auth.amazon.com":
                    session_token = fields[6].strip()
                    expires = fields[4]
                elif fields[0] == "midway-auth.amazon.com":
                    username = fields[6].strip()
    
    if not all([session_token, expires, username]):
        raise ValueError("Invalid cookie format. Run 'mwinit' to refresh.")
    
    # Check token expiration
    if time.time() > int(expires):
        raise SystemError("Midway token expired. Run 'mwinit' to renew.")
    
    return {"username": username, "session": session_token}
[]
class Locators:
    # Login Page Locators
    USERNAME_INPUT = (By.XPATH, "//input[@placeholder='Enter your Amazon username']")
    USERNAME_SUBMIT = (By.XPATH, "//input[@id='user_name_btn']")
    SECURITY_PIN_INPUT = (By.XPATH, "//input[@placeholder='Enter your security key PIN']")
    SECURITY_PIN_SUBMIT = (By.XPATH, "(//input[@value='Submit'])[2]")
    READ_ONLY = (By.XPATH, "//span[.='Read Only']")
    S3_ACCESS = (By.XPATH, "(//span[.='S3Access'])[2]")
    HOUR_ACCESS = (By.XPATH, "//span[.='1 Hour Access']")

    # Wiki Page Locators
    AMAZON_EMPLOYEES = (By.XPATH, "//span[.='Amazon Employees/Contractors']")
    INSTALL_APKS = (By.XPATH, "//a[.='install_apks_signed.zip']")
    Cookies = (By.XPATH, "//span[.='Accept']")
    DOWNLOAD_BUTTON = (By.XPATH, "//span[.='Download']")
    LM_APK = (By.XPATH, "//a[.='LMapk']")
    BUILD_LINK_ALEXA = (By.XPATH, "(//a[.='build'])[1]")
    ALEXA_APK = (By.XPATH, "(//span[.='alexa-auto-app_release_1.0-signed.apk'])[2]")
    BUILD_LINK_BMW = (By.XPATH, "(//a[.='build'])[2]")
    BMW_APK = (By.XPATH, "(//span[.='bmw-auto-app_release_1.0-signed.apk'])[2]")

    # Drive Page Locators
    DHS_DOWNLOAD = (By.XPATH, "(//a[contains(@title, '-int-dynamic.zip')])[last()]")
    DOWNLOAD_LINK = (By.XPATH, "//a[.='Download']")

class FirefoxBot:
    def __init__(self, progress_callback=None):
        self.download_path = self._create_download_directory()
        self.firefox_options = Options()
        self._set_download_preferences()
        
        # Try multiple approaches to get geckodriver
        self.service = None
        
        # Method 1: Try hardcoded paths
        geckodriver_paths = [
            '/opt/homebrew/bin/geckodriver',
            '/usr/local/bin/geckodriver'
        ]
        
        for path in geckodriver_paths:
            if os.path.exists(path):
                try:
                    self.service = Service(path)
                    print(f"Using geckodriver from: {path}")
                    break
                except Exception as e:
                    print(f"Failed to use geckodriver at {path}: {e}")
                    continue
        
        # Method 2: Try webdriver-manager if available
        if self.service is None and WEBDRIVER_MANAGER_AVAILABLE:
            try:
                driver_path = GeckoDriverManager().install()
                self.service = Service(driver_path)
                print(f"Using geckodriver from webdriver-manager: {driver_path}")
            except Exception as e:
                print(f"webdriver-manager failed: {e}")
        
        # Method 3: Let Selenium auto-detect from PATH
        if self.service is None:
            try:
                self.service = Service()
                print("Using geckodriver from system PATH")
            except Exception as e:
                print(f"Auto-detection failed: {e}")
                raise Exception("Could not locate geckodriver. Please install it manually.")
        
        self.driver = None
        self.progress_callback = progress_callback

    def _create_download_directory(self):
        folder_name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        current_dir = os.getcwd()
        download_path = os.path.join(current_dir, folder_name)
        
        if not os.path.exists(download_path):
            os.makedirs(download_path)
            print(f"Created download directory: {download_path}")
        
        return download_path

    def _set_download_preferences(self):
        self.firefox_options.set_preference("browser.download.folderList", 2)
        self.firefox_options.set_preference("browser.download.manager.showWhenStarting", False)
        self.firefox_options.set_preference("browser.download.dir", self.download_path)
        self.firefox_options.set_preference("browser.helperApps.neverAsk.saveToDisk", 
                                         "application/zip;application/octet-stream;application/x-zip;" +
                                         "application/x-zip-compressed;application/apk")

    def start_browser(self):
        try:
            self.driver = webdriver.Firefox(service=self.service, options=self.firefox_options)
            self.driver.maximize_window()
            self.driver.implicitly_wait(10)
            
            # Add Midway authentication cookies
            try:
                cookie = get_mwinit_cookie()
                self.driver.get('https://midway-auth.amazon.com')
                
                cookies = [
                    {
                        'domain': '.midway-auth.amazon.com',
                        'name': 'user_name',
                        'value': cookie['username'],
                        'path': '/',
                        'httpOnly': False,
                        'secure': True
                    },
                    {
                        'domain': '.midway-auth.amazon.com',
                        'name': 'session',
                        'value': cookie['session'],
                        'path': '/',
                        'httpOnly': True,
                        'secure': True
                    }
                ]
                
                for cookie_dict in cookies:
                    self.driver.add_cookie(cookie_dict)
                
                self.driver.refresh()
                print("Midway authentication cookies added successfully")
                
            except Exception as e:
                print(f"Warning: Could not add Midway cookies: {e}")
                print("You may need to run 'mwinit' or complete manual authentication")
            
            print("Firefox browser started successfully")
        except Exception as e:
            print(f"Error starting browser: {e}")
            raise

class DownloadManager:
    def __init__(self, progress_callback=None):
        self.firefox_bot = None
        self.progress_callback = progress_callback

    def update_progress(self, message, percentage):
        if self.progress_callback:
            self.progress_callback(message, percentage)
        print(f"{message} - {percentage}%")

    def download_files(self, selected_locales):
        try:
            self.firefox_bot = FirefoxBot()
            self.firefox_bot.start_browser()
            driver = self.firefox_bot.driver
            download_path = self.firefox_bot.download_path
            wait = WebDriverWait(driver, 20)

            # Login to Merlon
            self.update_progress("Opening Merlon login page...", 5)
            driver.get(URLs.MERLON_URL)
            sleep(3)

            # Try automatic authentication first, fallback to manual if needed
            try:
                # Check if already authenticated by looking for expected elements
                wait.until(EC.element_to_be_clickable(Locators.READ_ONLY))
                self.update_progress("Authentication successful!", 10)
            except TimeoutException:
                # Fallback to manual login
                self.update_progress("Please complete login manually in the browser window...", 10)
                input("Press Enter after you have completed the login process...")
                sleep(5)

            # Access settings
            self.update_progress("Setting up access...", 15)
            read_only = wait.until(EC.element_to_be_clickable(Locators.READ_ONLY))
            read_only.click()
            sleep(2)

            s3_access = wait.until(EC.element_to_be_clickable(Locators.S3_ACCESS))
            s3_access.click()
            sleep(2)

            hour_access = wait.until(EC.element_to_be_clickable(Locators.HOUR_ACCESS))
            hour_access.click()
            sleep(17)

            # Open new tab
            driver.execute_script("window.open('');")
            driver.switch_to.window(driver.window_handles[-1])

            # Download common files
            self.update_progress("Downloading install APKs...", 20)
            self._download_install_apks(driver, wait)

            self.update_progress("Downloading Alexa app...", 30)
            self._download_alexa_app(driver, wait)

            self.update_progress("Downloading BMW app...", 40)
            self._download_bmw_app(driver, wait)

            self.update_progress("Downloading DHS file...", 50)
            self._download_dhs_file(driver, wait)

            # Download locale-specific files
            progress = 50
            for locale in selected_locales:
                progress += 25
                self.update_progress(f"Downloading {locale} locale...", progress)
                if locale == "US":
                    self._download_us_locale(driver, wait)
                elif locale == "GB":
                    self._download_gb_locale(driver, wait)
                elif locale == "CA":
                    self._download_ca_locale(driver, wait)

            # Verify downloads
            self.update_progress("Waiting for downloads to finalize...", 90)
            sleep(15)  # Extended delay to ensure files are completely written

            # Verify downloads
            self.update_progress("Verifying downloads...", 95)
            if wait_for_downloads(download_path):
                self.update_progress("Downloads completed successfully!", 98)
                return True, download_path
            else:
                return False, "Download verification failed"

        except Exception as e:
            return False, str(e)
        finally:
            try:
                if self.firefox_bot and self.firefox_bot.driver:
                    self.firefox_bot.driver.quit()
            except Exception:
                pass

    def _download_install_apks(self, driver, wait):
        try:
            driver.get(URLs.Testapps)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

            try:
                cookies = wait.until(EC.element_to_be_clickable(Locators.Cookies))
                cookies.click()
                sleep(3)
            except (TimeoutException, NoSuchElementException):
                pass  # Cookies might not appear

            download_btn = wait.until(EC.element_to_be_clickable(Locators.DOWNLOAD_BUTTON))
            download_btn.click()
            sleep(4)
        except Exception as e:
            print(f"Error downloading install_apks_signed.zip: {e}")
            raise

    def _download_us_locale(self, driver, wait):
        try:
            driver.get(URLs.US)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            download_btn = wait.until(EC.element_to_be_clickable(Locators.DOWNLOAD_BUTTON))
            download_btn.click()
            sleep(4)
        except Exception as e:
            print(f"Error downloading US locale: {e}")
            raise

    def _download_gb_locale(self, driver, wait):
        try:
            driver.get(URLs.GB)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            download_btn = wait.until(EC.element_to_be_clickable(Locators.DOWNLOAD_BUTTON))
            download_btn.click()
            sleep(4)
        except Exception as e:
            print(f"Error downloading GB locale: {e}")
            raise

    def _download_ca_locale(self, driver, wait):
        try:
            driver.get(URLs.CA)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            download_btn = wait.until(EC.element_to_be_clickable(Locators.DOWNLOAD_BUTTON))
            download_btn.click()
            sleep(4)
        except Exception as e:
            print(f"Error downloading CA locale: {e}")
            raise

    def _download_alexa_app(self, driver, wait):
        try:
            driver.get(URLs.Alexaplus)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            alexa_apk = wait.until(EC.element_to_be_clickable(Locators.ALEXA_APK))
            alexa_apk.click()
            sleep(2)
            download_btn = wait.until(EC.element_to_be_clickable(Locators.DOWNLOAD_BUTTON))
            download_btn.click()
            sleep(4)
        except Exception as e:
            print(f"Error downloading Alexa app: {e}")
            raise

    def _download_bmw_app(self, driver, wait):
        try:
            driver.get(URLs.BMW)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            bmw_apk = wait.until(EC.element_to_be_clickable(Locators.BMW_APK))
            bmw_apk.click()
            sleep(2)
            download_btn = wait.until(EC.element_to_be_clickable(Locators.DOWNLOAD_BUTTON))
            download_btn.click()
            sleep(4)
        except Exception as e:
            print(f"Error downloading BMW app: {e}")
            raise

    def _download_dhs_file(self, driver, wait):
        try:
            driver.get(URLs.DRIVE_URL)
            sleep(5)
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
            sleep(2)
            dhs_element = wait.until(EC.presence_of_element_located(Locators.DHS_DOWNLOAD))
            driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", dhs_element)
            sleep(1)
            dhs_element.click()
            sleep(1)
            download_link = wait.until(EC.element_to_be_clickable(Locators.DOWNLOAD_LINK))
            download_link.click()
            sleep(15)
        except Exception as e:
            print(f"Error downloading DHS file: {e}")
            raise

    # def _download_dhs_file(self, driver, wait):
    #     try:
    #         driver.get(URLs.newDHS)
    #         sleep(5)
    #         # driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
    #         # sleep(2)
    #         # dhs_element = wait.until(EC.presence_of_element_located(Locators.DHS_DOWNLOAD))
    #         # driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", dhs_element)
    #         # sleep(1)
    #         # dhs_element.click()
    #         sleep(1)
    #         download_link = wait.until(EC.element_to_be_clickable(Locators.DOWNLOAD_LINK))
    #         download_link.click()
    #         sleep(4)
    #     except Exception as e:
    #         print(f"Error downloading DHS file: {e}")
    #         raise

def wait_for_downloads(download_path, timeout=1800):  # 30 minutes timeout
    """Wait for all downloads to complete by checking for .part files and file sizes"""
    start_time = time.time()
    last_size_check = {}
    no_change_count = 0
    min_files_required = 5  # Minimum number of files we expect
    
    print(f"\nWaiting for downloads to complete (timeout: {timeout//60} minutes)...")
    
    while time.time() - start_time < timeout:
        current_files = os.listdir(download_path)
        part_files = [f for f in current_files if f.endswith('.part')]
        completed_files = [f for f in current_files if f.endswith(('.apk', '.zip'))]
        
        # Calculate current sizes
        current_size_check = {}
        total_size = 0
        for file in current_files:
            file_path = os.path.join(download_path, file)
            if os.path.isfile(file_path):
                size = os.path.getsize(file_path)
                current_size_check[file] = size
                total_size += size

        # Show status every 30 seconds
        elapsed_time = int(time.time() - start_time)
        if elapsed_time % 30 == 0:
            minutes = elapsed_time // 60
            seconds = elapsed_time % 60
            print(f"\nDownload Status ({minutes}m {seconds}s elapsed):")
            print(f"Completed files: {len(completed_files)}")
            print(f"Files still downloading: {len(part_files)}")
            print(f"Total size downloaded: {total_size / (1024*1024):.2f} MB")

        if len(completed_files) >= min_files_required and not part_files:
            print("\nAll required files appear to be downloaded!")
            print(f"Found {len(completed_files)} files:")
            for file in completed_files:
                print(f"- {file}")
            return True

        if current_size_check == last_size_check:
            no_change_count += 1
            if no_change_count >= 10:  # No changes for ~5 minutes
                if len(completed_files) >= min_files_required:
                    print("\nDownloads appear to be complete (no changes detected).")
                    print(f"Found {len(completed_files)} files:")
                    for file in completed_files:
                        print(f"- {file}")
                    return True
        else:
            no_change_count = 0

        last_size_check = current_size_check
        time.sleep(30)

    print(f"\nTimeout reached after {timeout//60} minutes!")
    print(f"Files found: {len(completed_files)}")
    for file in completed_files:
        print(f"- {file}")
    
    return len(completed_files) >= min_files_required

if __name__ == "__main__":
    download_manager = DownloadManager()
    download_manager.download_files(["US", "GB"])  # For testing
