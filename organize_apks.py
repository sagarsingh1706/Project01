import os
import zipfile
import glob
import shutil
import sys
from datetime import datetime
import time

def get_latest_folder():
    """Find the most recent folder in the current directory"""
    try:
        current_dir = os.getcwd()
        folders = [d for d in os.listdir(current_dir) 
                  if os.path.isdir(os.path.join(current_dir, d)) 
                  and d.replace('-','').replace('_','').replace(' ','').isdigit()]
        
        if not folders:
            print("No date-formatted folders found!")
            return None
            
        latest_folder = max(folders, key=lambda x: datetime.strptime(x, "%Y-%m-%d_%H-%M-%S"))
        print(f"Latest folder found: {latest_folder}")
        return os.path.join(current_dir, latest_folder)
        
    except Exception as e:
        print(f"Error finding latest folder: {e}")
        return None

def verify_downloads(folder_path, max_wait=300):
    """Verify that all expected downloads are present in the folder"""
    start_time = time.time()
    required_files = {
        'alexa': 'alexa-auto-app_release_1.0-signed.apk',
        'bmw': 'bmw-auto-app_release_1.0-signed.apk',
        'install_zip': 'install_apks_signed.zip',
        'dynamic_zip': '-int-dynamic.zip',
        'lmapp': 'lmapp-'
    }
    
    while time.time() - start_time < max_wait:
        try:
            files = [f for f in os.listdir(folder_path) if 'unsigned' not in f.lower()]
            found_files = {
                'alexa': False,
                'bmw': False,
                'install_zip': False,
                'dynamic_zip': False,
                'lmapp': []
            }
            
            for file in files:
                if file == required_files['alexa']:
                    found_files['alexa'] = True
                elif file == required_files['bmw']:
                    found_files['bmw'] = True
                elif file == required_files['install_zip']:
                    found_files['install_zip'] = True
                elif required_files['dynamic_zip'] in file:
                    found_files['dynamic_zip'] = True
                elif (file.startswith(required_files['lmapp']) and 
                      file.endswith('-signed.apk') and 
                      'unsigned' not in file.lower()):
                    locale = get_locale_from_filename(file)
                    if locale:
                        found_files['lmapp'].append(locale)

            print("\nVerification Status:")
            print(f"Alexa APK: {'✓' if found_files['alexa'] else '✗'}")
            print(f"BMW APK: {'✓' if found_files['bmw'] else '✗'}")
            print(f"Install ZIP: {'✓' if found_files['install_zip'] else '✗'}")
            print(f"Dynamic ZIP: {'✓' if found_files['dynamic_zip'] else '✗'}")
            print(f"LM App Locales: {', '.join(found_files['lmapp']) if found_files['lmapp'] else '✗'}")

            if (found_files['alexa'] and found_files['bmw'] and 
                found_files['install_zip'] and found_files['lmapp']):
                print("\nRequired files found! Proceeding...")
                if not found_files['dynamic_zip']:
                    print("Note: Dynamic ZIP not found, but continuing with available files.")
                return True

            time.sleep(5)
            
        except Exception as e:
            print(f"Error during verification: {e}")
            return False

    print(f"\nTimeout reached after {max_wait} seconds")
    return False

def get_locale_from_filename(filename):
    """Extract locale from lmapp filename"""
    try:
        if filename.startswith('lmapp-'):
            parts = filename.split('-')
            if len(parts) > 1:
                return parts[1]
    except Exception as e:
        print(f"Error parsing locale from {filename}: {e}")
    return None

def extract_zip_files(folder_path):
    """Extract all ZIP files in the folder"""
    try:
        print("\n=== Extracting ZIP Files ===")
        zip_files = glob.glob(os.path.join(folder_path, "*.zip"))
        
        if not zip_files:
            print("No ZIP files found to extract!")
            return []

        extracted_files = []
        for zip_path in zip_files:
            try:
                zip_name = os.path.basename(zip_path)
                print(f"\nExtracting: {zip_name}")
                
                extract_folder = os.path.splitext(zip_path)[0]
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    zip_ref.extractall(extract_folder)
                    extracted_files.extend([os.path.join(extract_folder, f) for f in zip_ref.namelist()])
                print(f"✓ Successfully extracted to: {os.path.basename(extract_folder)}")
                
            except Exception as e:
                print(f"✗ Error extracting {zip_name}: {e}")
                continue
                
        return extracted_files
    except Exception as e:
        print(f"Error in extract_zip_files: {e}")
        return []

def organize_files_by_locale(folder_path):
    print("\n=== Starting Locale-based File Organization ===")
    
    # First, scan for all lmapp files and identify locales
    locales = set()
    all_files = []
    
    # Collect all files first
    for root, _, files in os.walk(folder_path):
        for file in files:
            # Skip unsigned files and zip files
            if 'unsigned' not in file.lower() and not file.endswith('.zip'):
                if file.endswith(('.apk', '.xml', '.sh')):
                    all_files.append((root, file))
                    # Identify locales from lmapp files
                    if file.startswith('lmapp-'):
                        locale = get_locale_from_filename(file)
                        if locale:
                            locales.add(locale)

    if not locales:
        print("No LM app files found!")
        return

    print(f"\nFound {len(locales)} locales: {', '.join(locales)}")

    # Process each locale
    for locale in locales:
        locale_folder = os.path.join(folder_path, f"locale_{locale}")
        os.makedirs(locale_folder, exist_ok=True)
        print(f"\nProcessing locale: {locale}")

        # Copy files
        for root, file in all_files:
            # Skip if it's another locale's lmapp
            if file.startswith('lmapp-'):
                file_locale = get_locale_from_filename(file)
                if file_locale != locale:
                    continue

            # Copy the file
            try:
                source_path = os.path.join(root, file)
                dest_path = os.path.join(locale_folder, file)
                shutil.copy2(source_path, dest_path)
                print(f"Copied: {file}")
            except Exception as e:
                print(f"Error copying {file}: {e}")

    # Print summary
    print("\n=== Organization Summary ===")
    for locale in locales:
        locale_folder = os.path.join(folder_path, f"locale_{locale}")
        files = os.listdir(locale_folder)
        print(f"\n{locale} folder contains {len(files)} files:")
        
        # Group by file type
        apk_files = [f for f in files if f.endswith('.apk')]
        xml_files = [f for f in files if f.endswith('.xml')]
        sh_files = [f for f in files if f.endswith('.sh')]
        
        if apk_files:
            print("\nAPK files:")
            for file in sorted(apk_files):
                print(f"- {file}")
        
        if xml_files:
            print("\nXML files:")
            for file in sorted(xml_files):
                print(f"- {file}")
            
        if sh_files:
            print("\nShell scripts:")
            for file in sorted(sh_files):
                print(f"- {file}")

def main(specific_folder=None):
    try:
        if specific_folder:
            folder_path = specific_folder
        elif len(sys.argv) > 1:
            folder_path = sys.argv[1]
        else:
            folder_path = get_latest_folder()
            
        if not folder_path:
            print("No valid folder found to process!")
            return False
            
        if not os.path.exists(folder_path):
            print(f"Error: The folder {folder_path} does not exist!")
            return False
        
        print(f"\nVerifying downloads in: {folder_path}")
        if not verify_downloads(folder_path):
            print("Download verification failed. Exiting.")
            return False
        
        print("\nExtracting ZIP files...")
        extracted_files = extract_zip_files(folder_path)
        if not extracted_files:
            print("Warning: No files were extracted from ZIPs")
        
        print("\nOrganizing files by locale...")
        organize_files_by_locale(folder_path)
        
        print("\nProcess completed successfully!")
        return True

    except Exception as e:
        print(f"Error in main organization process: {str(e)}")
        return False

if __name__ == "__main__":
    main()