import argparse
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse

# Import the specific warning class to disable it
from requests.packages.urllib3.exceptions import InsecureRequestWarning

# Correctly suppress the InsecureRequestWarning
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

def fetch_and_check_url(url):
    """
    Fetches a single URL, checks its content for keywords, and returns its category.
    Mimics 'curl -L --insecure'.

    Args:
        url (str): The URL to check.

    Returns:
        tuple: A tuple containing the URL and its determined category
               ('login', '404', 'error', 'extra').
    """
    try:
        response = requests.get(url, timeout=10, verify=False, allow_redirects=True)
        content = response.text.lower()

        if response.status_code == 404 or "not found" in content or "404" in content:
            return url, '404'
        if "username" in content:
            return url, 'login'
        return url, 'extra'
    except requests.exceptions.RequestException:
        return url, 'error'

def process_urls_in_parallel(urls, max_threads):
    """
    Uses a thread pool to process a list of URLs in parallel.

    Args:
        urls (list): A list of unique URLs to process.
        max_threads (int): The maximum number of parallel threads to use.

    Returns:
        dict: A dictionary categorizing URLs into 'login', '404', 'extra', and 'error'.
    """
    results = {'login': [], '404': [], 'extra': [], 'error': []}
    if not urls:
        return results
    total_urls = len(urls)

    with ThreadPoolExecutor(max_workers=max_threads) as executor:
        future_to_url = {executor.submit(fetch_and_check_url, url): url for url in urls}
        for i, future in enumerate(as_completed(future_to_url), 1):
            try:
                url, category = future.result()
                if category:
                    results[category].append(url)
            except Exception:
                url = future_to_url[future]
                results['error'].append(url)
            print(f"Progress: {i}/{total_urls} unique IPs checked...", end='\r')

    print(f"\nProcessing complete.                                   ")
    return results

def main():
    """
    Main function to parse arguments and orchestrate the URL processing.
    """
    parser = argparse.ArgumentParser(
        description="""
        A script to sort URLs from a file. It deduplicates by IP/hostname,
        fetches the remaining URLs in parallel, and categorizes them.
        """,
        epilog="""
        WARNING: Use this tool responsibly. A high thread count can strain servers.
        Start with a low number like 10 and increase cautiously.
        """
    )
    parser.add_argument("-i", "--input", required=True, help="Input file containing a list of URLs.")
    parser.add_argument("-t", "--threads", type=int, default=20, help="Number of parallel threads to use (default: 20).")
    args = parser.parse_args()

    try:
        with open(args.input, 'r') as f:
            # Step 1: Read all lines and clean them to get a list of raw URLs.
            all_urls = []
            for line in f:
                if line.strip():
                    url = line.strip().split(' ')[0]
                    all_urls.append(url)
            print(f"Read {len(all_urls)} total URL entries from '{args.input}'.")

            # Step 2: Filter the list to keep only one URL per unique hostname/IP.
            # A dictionary is used to store the hostname and the last URL seen for it.
            unique_host_urls = {}
            for url in all_urls:
                try:
                    # Extract the hostname (e.g., '59.103.236.135') from the URL
                    host = urlparse(url).hostname
                    if host:
                        unique_host_urls[host] = url
                except Exception:
                    # Ignore URLs that can't be parsed
                    continue
            
            # The final list of URLs to check are the values from our dictionary
            urls_to_check = list(unique_host_urls.values())
            print(f"Filtered down to {len(urls_to_check)} URLs, one for each unique IP/hostname.")

    except FileNotFoundError:
        print(f"[ERROR] Input file '{args.input}' not found.")
        return
    except Exception as e:
        print(f"[ERROR] Could not read the file: {e}")
        return

    # Step 3: Process the final, filtered list of URLs.
    sorted_results = process_urls_in_parallel(urls_to_check, args.threads)

    # Write the results to the output files
    with open('login.txt', 'w') as f:
        f.write('\n'.join(sorted(sorted_results['login'])))
    with open('404.txt', 'w') as f:
        f.write('\n'.join(sorted(sorted_results['404'])))
    with open('extra.txt', 'w') as f:
        f.write('\n'.join(sorted(sorted_results['extra'])))
    with open('error.txt', 'w') as f:
        f.write('\n'.join(sorted(sorted_results['error'])))

    # Print a final summary
    print("\n--- Summary ---")
    print(f"{len(sorted_results['login']):>5} URLs saved to login.txt")
    print(f"{len(sorted_results['404']):>5} URLs saved to 404.txt")
    print(f"{len(sorted_results['error']):>5} URLs saved to error.txt (due to connection/timeout issues)")
    print(f"{len(sorted_results['extra']):>5} URLs saved to extra.txt")

if __name__ == "__main__":
    main()
