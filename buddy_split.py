"""
Buddy Split CLI – Group Expense Tracker

This program is designed to help small groups track shared expenses in a fair, auditable way.
Each transaction is logged with a date, business name, buddy name, and amount owed.
Users can split bills, search past entries, edit mistakes, and manually override totals.

Intended for use by groups traveling together, managing shared costs, or settling debts over time.
Supports flexible input handling and fuzzy search to accommodate typos, inconsistent casing, and accessibility needs.

Built for reliability, transparency, and ease of use—especially for users with dyslexia or other input challenges.
"""


import csv
import difflib
import os
import shutil
import time 
from difflib import SequenceMatcher, get_close_matches
from datetime import datetime
from collections import defaultdict

# --- Constants ---
#LOG_FILE = "bill_log.csv"
#BACKUP_FILE = "log_backup.csv"
#ALIAS_FILE = "friend_aliases.csv" 
# --- Constants ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(SCRIPT_DIR, "bill_log.csv")
BACKUP_FILE = os.path.join(SCRIPT_DIR, "log_backup.csv")
ALIAS_FILE = os.path.join(SCRIPT_DIR, "friend_aliases.csv") 
# --- Global State ---
__aliases_map = {} 

# --- Utility Functions ---

def normalize(s):
    """Normalize a string for fuzzy matching and storage."""
    return s.strip().lower() if isinstance(s, str) else ""

def is_zero(amount, tolerance=0.01):
    """Checks if a floating point amount is negligible (effectively zero)."""
    return abs(amount) < tolerance

def safe_read_amount(row, default_value=0.0):
    """Safely converts 'amount_owed' from a row to a float. Returns default_value on error."""
    value_str = row.get('amount_owed', str(default_value))
    try:
        return float(value_str.strip())
    except (ValueError, TypeError):
        # This handles the corruption case without crashing.
        return default_value

def is_close_match(value, targets, threshold=0.6):
    """
    Checks if a string (value, from the log) is a close match to any string 
    in targets (user input), incorporating both fuzzy ratio and substring checks
    to handle partial business name searches.
    """
    log_value = normalize(value)
    
    for t in targets:
        target_input = normalize(t)
        
        # 1. Substring Check: Handles cases where the user inputs a short partial name (e.g., 'sun' in 'sunset')
        if target_input in log_value and target_input:
            return True
            
        # 2. Fuzzy Match Check: Handles misspellings of the full name
        if SequenceMatcher(None, target_input, log_value).ratio() >= threshold:
             return True
             
    return False

def normalize_date(date_str):
    """Converts MM-DD-YYYY or YYYY-MM-DD date strings to consistent YYYY-MM-DD format."""
    date_str = date_str.strip().replace('/', '-') 
    
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return date_str
    except ValueError:
        pass

    try:
        dt_obj = datetime.strptime(date_str, "%m-%d-%Y")
        return dt_obj.strftime("%Y-%m-%d")
    except ValueError:
        return date_str 

def format_date_for_display(date_str):
    """Converts YYYY-MM-DD (storage format) to MM-DD-YYYY (display format)."""
    try:
        dt_obj = datetime.strptime(date_str, "%Y-%m-%d")
        return dt_obj.strftime("%m-%d-%Y")
    except ValueError:
        return date_str

def generate_bill_id():
    """Generates a simple, unique ID based on a timestamp."""
    return str(int(time.time() * 1000000))

def write_log(log):
    """Writes the entire log list back to the CSV file."""
    fieldnames=["date", "business", "friend_name", "amount_owed", "status", "bill_id"]
    with open(LOG_FILE, "w", newline='') as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(log)

def read_log():
    """Reads the entire log from the CSV file."""
    try:
        with open(LOG_FILE, "r", newline='') as file:
            reader = csv.DictReader(file)
            return list(reader)
    except FileNotFoundError:
        return []
    except Exception as e:
        print(f"Error reading log file: {e}")
        return []

def backup_log():
    """Copies the current log file to a backup file."""
    if os.path.exists(LOG_FILE):
        try:
            shutil.copy(LOG_FILE, BACKUP_FILE)
        except Exception as e:
            print(f"Error creating backup: {e}")

# --- Alias Management Functions --- 

def read_aliases():
    """Reads the alias map from the CSV file."""
    aliases = {}
    try:
        with open(ALIAS_FILE, "r", newline='') as file:
            reader = csv.DictReader(file)
            for row in reader:
                aliases[normalize(row['alias'])] = row['standard_name']
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"Error reading alias file: {e}")
        
    return aliases

def write_aliases(aliases):
    """Writes the alias map back to the CSV file."""
    alias_data = [{'alias': k, 'standard_name': v} for k, v in aliases.items()]
    try:
        with open(ALIAS_FILE, "w", newline='') as file:
            fieldnames = ['alias', 'standard_name']
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(alias_data)
    except Exception as e:
        print(f"Error writing alias file: {e}")

def get_standard_name(input_name, aliases):
    """
    Checks if an input name (alias) is known. If not, sets the input name 
    (Title case or uppercase for acronyms) as the new standard name and alias.
    Returns the standard (Title case) name.
    """
    if not input_name:
        return ""
        
    normalized_input = normalize(input_name)
    
    # NEW LOGIC: Force acronyms (like JP) to uppercase instead of Title Case ('Jp').
    # Check if the name is short (<= 3 chars) and potentially an acronym.
    if len(input_name.split()) == 1 and len(input_name) <= 3 and any(c.isupper() for c in input_name):
        standard_name_title = input_name.upper()
    else:
        # Otherwise, use standard Title Case (Mike, John Smith)
        standard_name_title = input_name.title()


    # 1. Check the normalized input first to ensure case variations (jp, Jp, JP)
    # always map to the same standard name.
    if normalized_input in aliases:
        return aliases[normalized_input]

    # 2. If it's a new name, save the normalized input as the alias key, 
    # and the standardized name (Title/Upper) as the standard name.
    aliases[normalized_input] = standard_name_title
    write_aliases(aliases)
    return standard_name_title

# ---------- Universal Input Wrapper ----------

def get_raw_input(prompt):
    """Base function for getting user input and handling 'exit'/'back'."""
    response = input(prompt).strip()
    if response.lower() == 'exit':
        print("Exiting program.")
        exit()
    if response.lower() == 'back':
        return None
    return response

def get_typed_input(prompt, target_type, min_limit=0, max_limit=None):
    """
    Prompts for input, converts to target_type (float/int), and enforces min/max limits.
    (Variable names changed from min_val/max_val to min_limit/max_limit for clarity)
    """
    type_name = target_type.__name__
    while True:
        value = get_raw_input(prompt)
        if value is None:
            return None
        try:
            typed_value = target_type(value)
            
            if typed_value < min_limit:
                print(f"Value must be non-negative (>= {min_limit}).")
                continue
            if max_limit is not None and typed_value > max_limit:
                # Use round() here as max_limit will be a balance, subject to float errors
                if round(typed_value, 2) > round(max_limit, 2):
                    print(f"Oops! That value can't exceed ${max_limit:.2f}.")
                    continue
            return typed_value
        except ValueError:
            print(f"Enter a valid {type_name}.")

def get_confirmation(prompt):
    """
    Prompts the user for a yes/no response and validates it.
    Returns True for yes, False for no, and keeps prompting on invalid input.
    """
    while True:
        response = get_raw_input(prompt)
        
        if response is None:
            return False 
        
        normalized_response = response.strip().lower()
        
        if normalized_response in ['y', 'yes']:
            return True
        elif normalized_response in ['n', 'no']:
            return False
        else:
            print("Invalid response. Please enter 'y' (yes) or 'n' (no).")

# ---------- Core Logic ---

def calculate_split(total, tip_rate, num_people):
    """Calculates the grand total and the equal split amount."""
    tip = total * (tip_rate / 100)
    grand_total = total + tip
    per_person = round(grand_total / num_people, 2)
    return round(grand_total, 2), per_person

# --- Display Helpers ---

def _display_bill_summary_details(rows):
    """Displays the formatted details of a single transaction group."""
    bill_total = sum(safe_read_amount(row) for row in rows)
    
    # The payer is assumed to be the friend on the first row
    payer = rows[0].get('friend_name', 'UNKNOWN') 
    date = format_date_for_display(rows[0].get('date', 'N/A'))
    business = rows[0].get('business', 'N/A')
    status = rows[0].get('status', 'open').upper()
    bill_id = rows[0].get('bill_id', 'NO_ID')
    display_id = bill_id[:8] + '...' if bill_id != 'NO_ID' else 'NO_ID' 

    print("-" * 50)
    print(f"Bill: {business} on {date}")
    print(f"Paid by: {payer:<15} | Total Cost: ${bill_total:.2f} | Status: {status}")
    print(f"ID: {display_id}")
    print("Your splits:")
    
    for row in rows:
        amount = safe_read_amount(row)
        if amount == 0.0 and row.get('amount_owed') not in ('0', '0.0', '0.00', '0.000', ''):
            display_amount = "--- CORRUPT ---"
        else:
            display_amount = f"${amount:.2f}"
        
        print(f"  - {row.get('friend_name', 'N/A'):<15}: {display_amount}")
    
    return bill_total

def _display_transfers(settlements):
    """Displays the minimal transfers in a clean, aligned format."""
    print("\n--- The Fewest Payments Needed ---")
    print(f"{'PAYER':<15} {'RECIPIENT':<15} {'AMOUNT':>10}")
    print("-" * 40)
    for i, s in enumerate(settlements, 1):
         print(f"{i}. {s['payer']:<13} {s['recipient']:<15} ${s['amount']:>9.2f}")
    print("-" * 40)

# --- Settlement Logic Helper ---

def _record_settlement_transfer(debtor, creditor, amount_paid):
    """Creates two transfer entries in the log to reflect a payment."""
    settlement_id = generate_bill_id()
    today_date_log = datetime.today().strftime("%Y-%m-%d")
    settlement_business = f"SETTLEMENT: {debtor} -> {creditor}"
    
    new_log_entries = [
        {
            'date': today_date_log, 
            'business': settlement_business,
            'friend_name': debtor, 
            'amount_owed': f"{-amount_paid:.2f}",
            'status': 'transfer', 
            'bill_id': settlement_id
        },
        {
            'date': today_date_log, 
            'business': settlement_business,
            'friend_name': creditor, 
            'amount_owed': f"{amount_paid:.2f}", 
            'status': 'transfer',
            'bill_id': settlement_id
        }
    ]
    
    log_to_write = read_log()
    log_to_write.extend(new_log_entries)
    write_log(log_to_write)
    
    print(f"\nSettlement recorded: {debtor} paid {creditor} ${amount_paid:.2f}.")
    print(f"(A new transfer entry was added to the log - you're all set!)")
    print("\n**Please run Option 4 again to see the updated balances.**")


def split_new_bill():
    print("\n--- Split a New Bill ---")
    
    # 1. Date Input: Standardize to YYYY-MM-DD for storage/comparison
    date_to_log = None
    while True:
        today_mmddyyyy = datetime.today().strftime("%m-%d-%Y")
        date_input = get_raw_input(f"Enter date (MM-DD-YYYY) or press Enter for today [{today_mmddyyyy}]: ")
        
        if date_input is None: return

        if date_input == "":
            date_to_log = datetime.today().strftime("%Y-%m-%d")
            break
        
        # Use normalize_date to attempt conversion and check format
        normalized = normalize_date(date_input)
        try:
             # Ensure the normalized date is actually parsable as YYYY-MM-DD to guarantee a valid date
            datetime.strptime(normalized, "%Y-%m-%d")
            date_to_log = normalized
            break
        except ValueError:
            print("Invalid date format. Please use MM-DD-YYYY.")
            
    # 2. Business Input
    business = get_raw_input("Enter business name: ")
    if business is None or business == "": return

    # 3. Total Amount Input
    total = get_typed_input("Enter total bill amount before tip: ", float)
    if total is None: return

    # 4. Tip Percentage Input
    tip_percent = 0.0
    while True:
        tip_input = get_raw_input("Enter tip percentage (e.g. 20 for 20%) or press Enter for 0%: ")
        if tip_input is None: return
        
        if tip_input == "":
            break
        try:
            tip_percent = float(tip_input)
            if tip_percent < 0:
                print("Tip can't be negative.")
                continue
            break
        except ValueError:
            print("Enter a valid number for tip percentage.")

    # 5. Payer and Count Input
    payer = get_raw_input("Who paid this bill? ")
    if payer is None or payer == "": return
    
    global __aliases_map 
    payer = get_standard_name(payer, __aliases_map)

    # Renamed min_val to min_limit
    count = get_typed_input("How many people are splitting this bill (including payer)? ", int, min_limit=1)
    if count is None: 
        print("Okay, skipping the split for now.")
        return
    
    friends = [payer]
    if count > 1:
        print(f"\n{payer}'s been added as the payer.")
        print(f"Enter the names of the remaining {count - 1} people (one per line):")
        for i in range(count - 1):
            while True:
                name = get_raw_input(f"Person {i+2}: ")
                if name is None: return
                if name.strip():
                    friends.append(get_standard_name(name.strip(), __aliases_map))
                    break
                else:
                    print("Name cannot be empty.")
    
    if not friends:
        print("Can't split a bill with no participants.")
        return

    # Generate a unique ID for this new transaction group
    new_bill_id = generate_bill_id()

    # Calculate split
    grand_total, split_amount = calculate_split(total, tip_percent, len(friends))

    # Apply rounding correction to the first person
    subtotal = round(split_amount * len(friends), 2)
    correction = round(grand_total - subtotal, 2)
    
    final_splits = {friend: split_amount for friend in friends}
    final_splits[friends[0]] = round(final_splits[friends[0]] + correction, 2)
    
    print(f"\n{business} on {date_to_log}") 
    print(f"Paid by: {payer}")
    print(f"Total with tip: ${grand_total:.2f} ({tip_percent:.1f}%)")
    print(f"Split among {len(friends)} people:")
    
    for friend in friends:
        print(f"  {friend}: ${final_splits[friend]:.2f}")
    
    # Log the transaction
    try:
        file_exists = os.path.isfile(LOG_FILE) and os.path.getsize(LOG_FILE) > 0

        with open(LOG_FILE, "a", newline='') as file:
            fieldnames = ['date', 'business', 'friend_name', 'amount_owed', 'status', 'bill_id']
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            
            if not file_exists:
                 writer.writeheader()
                 
            for friend, amount in final_splits.items():
                writer.writerow({
                    'date': date_to_log, 
                    'business': business, 
                    'friend_name': friend, 
                    'amount_owed': f"{amount:.2f}",
                    'status': 'open', 
                    'bill_id': new_bill_id 
                })
        print("\nTransaction saved to log.")
    except Exception as e:
        print(f"Error writing to log: {e}")

def search_log():
    log = read_log()
    if not log:
        print("No transactions found to search.")
        return

    print("\n--- Search Past Transactions ---")
    print("Search Options:")
    print("1. By Business Name (Fuzzy Match)")
    print("2. By Friend Group (Fuzzy Match)")
    print("3. By Date Range (MM-DD-YYYY)") 
    print("4. Back to Main Menu") # Changed "Return" to "Back"
    print("Type 'back' or 'exit' at any prompt to cancel.")

    choice = get_raw_input("What's your search type? ").strip().lower()

    if choice in ['back', 'exit', '4']:
        print("Returning to main menu.")
        return

    results = []

    if choice == '1':
        target = get_raw_input("Enter business name: ").strip()
        if target is None: return

        for row in log:
            if is_close_match(row.get('business', ''), [target]):
                results.append(row)
    
    elif choice == '2':
        targets_input = get_raw_input("Enter friend names (comma-separated): ")
        if targets_input is None: return
        
        raw_targets = [name.strip() for name in targets_input.split(',')]
        global __aliases_map
        
        search_names = set()
        for name in raw_targets:
            normalized_name = normalize(name)
            if normalized_name in __aliases_map:
                search_names.add(__aliases_map[normalized_name])
            else:
                search_names.add(get_standard_name(name, __aliases_map)) 

        search_list = list(search_names)
        
        for row in log:
            friend_name_in_log = row.get('friend_name', '')
            if is_close_match(friend_name_in_log, search_list):
                results.append(row)
                
    elif choice == '3':
        start_date_input = get_raw_input("Enter start date (MM-DD-YYYY) [Default: All Time]: ").strip()
        if start_date_input is None: return
        end_date_input = get_raw_input("Enter end date (MM-DD-YYYY) [Default: All Time]: ").strip()
        if end_date_input is None: return

        start_date = normalize_date(start_date_input) if start_date_input else "0000-01-01"
        end_date = normalize_date(end_date_input) if end_date_input else "9999-12-31"

        for row in log:
            row_date = row.get('date', '')
            if start_date <= row_date <= end_date:
                results.append(row)
    
    else:
        print("Invalid choice.")
        return

    # --- UPDATED DISPLAY LOGIC (Now using _display_bill_summary_details) ---
    if results:
        print("\n--- Search Results ---")
        
        # 1. Group results by bill_id to reconstruct full transactions
        grouped_transactions = defaultdict(list)
        for row in results:
            bill_id = row.get('bill_id', 'NO_ID')
            grouped_transactions[bill_id].append(row)

        final_total_spent = 0.0

        # 2. Process and display each unique transaction group
        for _, rows in grouped_transactions.items():
            final_total_spent += _display_bill_summary_details(rows)

        print("-" * 50)
        print(f"\nOverall Total Spent Across Matching Bills: ${final_total_spent:.2f}")

    else:
        print("No matching transactions found. Try different search terms!") 

    get_raw_input("Press Enter to return to the main menu...")


def edit_transaction_core(log, selected_rows, selected_date, selected_business, selected_bill_id):
    """Core logic loop for editing a single transaction split."""
    
    try:
        original_total = sum(safe_read_amount(r) for r in selected_rows)
    except ValueError:
        print("Error: Amounts in log are invalid. Cannot edit.")
        return

    manual_overrides = set()
    display_date = format_date_for_display(selected_date)

    while True:
        print(f"\nCurrent Bill Summary for {selected_business} on {display_date} (ID: {selected_bill_id[:8]}...):")
        current_total = sum(safe_read_amount(row) for row in selected_rows)
        print(f"Total Bill: ${current_total:.2f}")
        for i, row in enumerate(selected_rows):
            amount = safe_read_amount(row)
            if amount == 0.0 and row.get('amount_owed') not in ('0', '0.0', '0.00', '0.000', ''):
                display_amount = "--- CORRUPT ---"
            else:
                display_amount = f"${amount:.2f}"
                
            override_status = " (MANUAL OVERRIDE)" if row['friend_name'] in manual_overrides else ""
            print(f" {i+1}. {row['friend_name']}: {display_amount}{override_status}")

        print(f"\nEdit Options for {selected_business} on {display_date}:")
        print("1. Edit a single person's owed amount")
        print("2. Change the total bill and rebalance everyone")  
        print("3. Finish and save")
        choice = get_raw_input("What's the edit type you want? ")  

        if choice is None or choice.lower() in ['3']:
            break
        
        if choice.lower() == '2':
            # --- Option 2: Edit Total Bill and Rebalance All ---
            new_total = get_typed_input("Enter new total bill amount (must be >= 0): ", float)
            if new_total is None: continue
            
            original_total = new_total
            manual_overrides.clear()

            split = round(new_total / len(selected_rows), 2)
            
            for r in selected_rows:
                r['amount_owed'] = f"{split:.2f}"

            subtotal = round(split * len(selected_rows), 2)
            correction = round(new_total - subtotal, 2)
            if correction != 0:
                selected_rows[0]['amount_owed'] = f"{split + correction:.2f}"

            print("Total updated and everyone's shares have been rebalanced.")

        elif choice.lower() == '1':
            # --- Option 1: Edit Single Person's Amount ---
            friend = get_raw_input("Enter friend's name or number (1-{}): ".format(len(selected_rows))).strip()
            if friend is None: continue
            
            try:
                index = int(friend) - 1
                if 0 <= index < len(selected_rows):
                    row = selected_rows[index]
                else:
                    print("Invalid number selection.")
                    continue
            except ValueError:
                row = next((r for r in selected_rows if is_close_match(r['friend_name'], [friend])), None)
                if not row:
                    friend_names = [r['friend_name'] for r in selected_rows]
                    suggestions = get_close_matches(friend, friend_names, n=3, cutoff=0.6)
                    if suggestions:
                        print(f"Friend '{friend}' isn't here. Did you mean: {', '.join(suggestions)}?")  
                    else:
                        print(f"Friend '{friend}' not found in this transaction.")
                    continue

            new_amount = get_typed_input(f"Enter new amount for {row['friend_name']} (Current: ${safe_read_amount(row):.2f}): ", float)
            if new_amount is None: continue

            row['amount_owed'] = f"{new_amount:.2f}"
            manual_overrides.add(row['friend_name'])

            locked_total = sum(safe_read_amount(r) for r in selected_rows if r['friend_name'] in manual_overrides)
            unlocked = [r for r in selected_rows if r['friend_name'] not in manual_overrides]

            if unlocked:
                remaining = round(original_total - locked_total, 2)
                
                if remaining < 0:
                    print(f"Warning: Manual edits now exceed the original total (${original_total:.2f}). Unlocked members will receive negative amounts!") 
                
                split = round(remaining / len(unlocked), 2)
                for r in unlocked:
                    r['amount_owed'] = f"{split:.2f}"

                subtotal = round(split * len(unlocked), 2)
                correction = round(remaining - subtotal, 2)
                if correction != 0 and unlocked:
                    current_amount = safe_read_amount(unlocked[0])
                    unlocked[0]['amount_owed'] = f"{current_amount + correction:.2f}"

                print("Amount updated and others rebalanced.")
            else:
                current_total = sum(safe_read_amount(r) for r in selected_rows)
                print(f"All members manually set. New transaction total is ${current_total:.2f}.")

        else:
            print("Invalid choice.")

    write_log(log)
    print("Transaction edit saved successfully.")


def edit_log():
    """Finds a transaction group to edit and calls the core editing loop."""
    backup_log()
    log = read_log()
    if not log:
        print("No transactions found to edit.")
        return

    business = get_raw_input("Enter business name to edit: ").strip()
    if business is None or business == "": return

    matches = [row for row in log if is_close_match(row.get('business', ''), [business])]
    if not matches:
        print("No matching transactions found.")
        return

    split_keys = sorted(list(set(
        (row['date'], row['business'], row.get('bill_id', 'NO_ID')) for row in matches
    )))

    if len(split_keys) > 1:
        print("\nMultiple splits found for this business:")
        for i, (date, business_name, bill_id) in enumerate(split_keys, 1):
            rows = [r for r in matches if r.get('bill_id', 'NO_ID') == bill_id]
            total = sum(safe_read_amount(r) for r in rows)
            friends = ', '.join(sorted(set(r['friend_name'] for r in rows)))
            display_date = format_date_for_display(date)
            display_id = bill_id[:8] + '...' if bill_id != 'NO_ID' else 'NO_ID' 
            print(f"{i}: {display_date} | {business_name:<20} | ${total:.2f} | {friends} (ID: {display_id})")
        
        choice = get_raw_input("Select which split to edit (number): ")
        if choice is None: return
        try:
            selected_date, selected_business, selected_bill_id = split_keys[int(choice) - 1]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return
    else:
        selected_date, selected_business, selected_bill_id = split_keys[0]

    selected_rows = [
        row for row in log
        if row.get('bill_id', 'NO_ID') == selected_bill_id
    ]
    
    display_date = format_date_for_display(selected_date)
    print("\n--- Transaction Group Selected ---")
    print(f"Transaction: {display_date} | {selected_business} (ID: {selected_bill_id[:8]}...)")
    print("1. Enter edit mode (Modify splits or total)")
    print("2. Delete this entire transaction group")
    
    action_choice = get_raw_input("What do you want to do (1-2, or 'back')? ")  
    if action_choice is None:
        return
        
    if action_choice == '2':
        if get_confirmation(f"You sure you want to delete ALL records for {selected_business} on {display_date} (ID: {selected_bill_id[:8]}...)? (Y/N): "): 
            new_log = [
                row for row in log
                if row.get('bill_id', 'NO_ID') != selected_bill_id
            ]
            write_log(new_log)
            print("Transaction group deleted successfully. ") 
        else:
            print("Deletion cancelled.")
        return
        
    elif action_choice == '1':
        edit_transaction_core(log, selected_rows, selected_date, selected_business, selected_bill_id)
    
    else:
        print("Invalid choice.")


def calculate_balances():
    """
    Prompts for a date range and calculates the net balance for all friends
    only for transactions within that range that are marked 'open' or 'transfer'.
    Offers to mark them as 'settled' afterward.
    """
    log = read_log()
    if not log:
        print("\nNo transactions found to calculate balances.")
        get_raw_input("Press Enter to return to the main menu...")
        return
        
    print("\n--- Let's Settle Up! ---") 
    print("Enter a date range to check balances (e.g., for a specific vacation or trip).")
    print("Leave date fields empty to include ALL dates.")
    
    start_date_input = get_raw_input("Enter start date (MM-DD-YYYY) [Default: All Time]: ")
    if start_date_input is None: return
    end_date_input = get_raw_input("Enter end date (MM-DD-YYYY) [Default: All Time]: ")
    if end_date_input is None: return

    start_date = normalize_date(start_date_input) if start_date_input else "0000-01-01"
    end_date = normalize_date(end_date_input) if end_date_input else "9999-12-31"
    
    # 1. Filter log entries based on status and date range
    filtered_rows = [
        row for row in log 
        if (row.get('status', 'open').lower() in ('open', 'transfer')) and (start_date <= row.get('date', '') <= end_date)
    ]

    if not filtered_rows:
        print("\nNo open transactions found in that date range. Everyone's all good!")  
        get_raw_input("Press Enter to return to the main menu...")
        return
        
    # 2. Calculate Net Balances
    transactions = defaultdict(list)
    for row in filtered_rows:
        transactions[(row.get('date', 'N/A'), row.get('business', 'N/A'), row.get('bill_id', 'NO_ID'))].append(row)

    net_balances = defaultdict(float)

    for _, rows in transactions.items():
        if not rows: continue
        
        is_transfer = any(r.get('status', '').lower() == 'transfer' for r in rows)
        
        if is_transfer:
            for row in rows:
                friend_name = row.get('friend_name')
                amount_owed = safe_read_amount(row)
                
                # Debtor's Payment (amount_owed is negative, e.g., -500): 
                # -> ADDING the absolute value REDUCES the debtor's overall debt (moves balance toward 0).
                if amount_owed < 0:
                    net_balances[friend_name] += abs(amount_owed) 
                # Creditor's Receipt (amount_owed is positive, e.g., +500): 
                # -> SUBTRACTING the receipt REDUCES the creditor's total amount owed.
                elif amount_owed > 0:
                    net_balances[friend_name] -= amount_owed 
                
        else:
            payer = rows[0].get('friend_name', 'UNKNOWN')
            total_bill = sum(safe_read_amount(r) for r in rows)
            
            # Payer is credited the full bill amount
            net_balances[payer] += total_bill
            
            # All participants (including the payer) are debited their split amount
            for row in rows:
                friend_name = row.get('friend_name')
                amount_owed = safe_read_amount(row)
                net_balances[friend_name] -= amount_owed

    # 3. Separate into Debtors and Creditors (for display)
    debtors = [] 
    creditors = []
    
    for friend, balance in net_balances.items():
        # Use is_zero to filter out people who have settled up
        if is_zero(balance): continue
        
        if balance < 0:
            debtors.append({'name': friend, 'amount': round(abs(balance), 2)})
        else:
            creditors.append({'name': friend, 'amount': round(balance, 2)})

    debtors.sort(key=lambda x: x['amount'], reverse=True)
    creditors.sort(key=lambda x: x['amount'], reverse=True)

    # 4. Calculate Settlements (Minimal Transfers)
    settlements = []
    # Renamed debtors_to_settle to working_debtors for clarity
    working_debtors = sorted([d.copy() for d in debtors], key=lambda x: x['amount'], reverse=True)
    # Renamed creditors_to_settle to working_creditors for clarity
    working_creditors = sorted([c.copy() for c in creditors], key=lambda x: x['amount'], reverse=True)
    
    debtor_index = 0
    creditor_index = 0
    
    while debtor_index < len(working_debtors) and creditor_index < len(working_creditors):
        debtor = working_debtors[debtor_index]
        creditor = working_creditors[creditor_index]
        
        transfer_amount = min(debtor['amount'], creditor['amount'])
        
        if is_zero(transfer_amount): 
             # Safety net for index if transfer is negligible due to floating point error
             if debtor['amount'] > creditor['amount']:
                 creditor_index += 1
             else:
                 debtor_index += 1
             continue

        settlements.append({'payer': debtor['name'], 'recipient': creditor['name'], 'amount': transfer_amount})
        
        debtor['amount'] -= transfer_amount
        creditor['amount'] -= transfer_amount

        # Use is_zero check for reliable float comparison
        if is_zero(debtor['amount']): debtor_index += 1
        if is_zero(creditor['amount']): creditor_index += 1

    # 5. Display Results
    display_start = format_date_for_display(start_date_input) if start_date_input else 'ALL TIME' 
    display_end = format_date_for_display(end_date_input) if end_date_input else 'ALL TIME' 

    print("\n" + "="*50)
    print(f"=== WHO OWES WHO REPORT: {display_start} to {display_end} ===") 
    print("="*50)
    
    if debtors or creditors:
        print("\n--- Summary of Net Positions ---")
        print(f"\n{'- Money Owed To You -':<25}") 
        if creditors:
            for c in creditors: print(f"  {c['name']:<15} is owed a total of ${c['amount']:.2f}") 
        else: print("  (No one)")

        print(f"\n{'- Who Owes Someone -':<25}") 
        if debtors:
            for d in debtors: print(f"  {d['name']:<15} owes a total of ${d['amount']:.2f}") 
        else: print("  (No one owes)")
            
    if settlements:
        _display_transfers(settlements)
    elif not debtors and not creditors:
        print("Everyone is settled up! Zero net balances in this range.")


    # 6. Settlement Option (Interactive)
    if settlements:
        print("\n--- Settle Up Time (Record a Payment) ---")  
        
        # Display valid payers and recipients
        valid_payers = {d['name']: d['amount'] for d in debtors}
        valid_recipients = {c['name']: c['amount'] for c in creditors}
        
        while True:
            print("\nAvailable Debtors (The People Paying): " + ", ".join(valid_payers.keys()))  
            debtor_input = get_raw_input("Enter name of person PAYING (Debtor), or press Enter to skip settlement: ")
            
            if debtor_input is None or debtor_input == '': break
            
            debtor_standard_name = get_standard_name(debtor_input, __aliases_map)
            
            if debtor_standard_name not in valid_payers:
                print(f"'{debtor_standard_name}' isn't listed as someone who needs to pay.")  
                continue
                
            max_amount = valid_payers[debtor_standard_name]
            
            # --- Get Recipient ---
            print("Available Creditors (The People Getting Paid): " + ", ".join(valid_recipients.keys()))  
            recipient_input = get_raw_input(f"Enter name of person RECEIVING payment (Creditor): ")
            
            if recipient_input is None: continue
            
            creditor_standard_name = get_standard_name(recipient_input, __aliases_map)
            
            if creditor_standard_name not in valid_recipients:
                print(f"'{creditor_standard_name}' isn't currently listed as someone who should be receiving money.")  
                continue

            # --- Get Amount ---
            amount_paid = get_typed_input(
                f"Enter amount {debtor_standard_name} paid to {creditor_standard_name} (Max potential: ${max_amount:.2f}): ", 
                float, 
                max_limit=max_amount # Limiting max input to the debtor's total current debt
            )
            
            if amount_paid is None or is_zero(amount_paid): continue
            
            if get_confirmation(f"Confirm settlement: {debtor_standard_name} paid {creditor_standard_name} ${amount_paid:.2f}? (Y/N): "):
                 _record_settlement_transfer(debtor_standard_name, creditor_standard_name, amount_paid)
                 # After recording, break out to force a recalculation
                 return

            else:
                print("Settlement cancelled.")
                
    
    get_raw_input("\nPress Enter to return to the main menu...")


# ---------- Main Menu ----------
def main():
    # Perform initial setup / cleanup
    print("Initializing Smart Bill Splitter...")
    
    global __aliases_map
    __aliases_map = read_aliases()
    
    log = read_log()
    required_fields = {"date", "business", "friend_name", "amount_owed", "status", "bill_id"}
    
    current_fields = set(log[0].keys()) if log else set()

    # FIX: Add a specific alias consolidation step for common acronym confusion (JP vs Jp)
    normalized_jp = normalize("JP")
    canonical_jp = "JP"
    
    if normalized_jp in __aliases_map or any(v == "Jp" for v in __aliases_map.values()):
        __aliases_map[normalized_jp] = canonical_jp
        
        for alias, standard_name in list(__aliases_map.items()):
            if standard_name == "Jp":
                __aliases_map[alias] = canonical_jp
                
        write_aliases(__aliases_map)
        
    # Check if log needs fixing
    if log and not all(field in current_fields for field in required_fields):
        print("Warning: Log file format is inconsistent. Attempting cleanup (adding 'status'/'bill_id' and normalizing dates).")
        
        old_groups = defaultdict(list)
        
        # --- FIX Log Data Consistency ---
        for row in log:
            row['date'] = normalize_date(row.get('date', ''))
            
            if 'friend_name' in row:
                row['friend_name'] = get_standard_name(row['friend_name'], __aliases_map)
                
            group_key = (row.get('date', ''), row.get('business', ''))
            old_groups[group_key].append(row)

        new_log = []
        for _, rows in old_groups.items():
            has_id = all(row.get('bill_id') for row in rows)
            
            if not has_id or not all(row.get('status') for row in rows):
                new_id = generate_bill_id()
            else:
                new_id = rows[0].get('bill_id')
                
            for row in rows:
                if 'status' not in row: row['status'] = 'open'
                if 'bill_id' not in row or row['bill_id'] == '': row['bill_id'] = new_id
                
                for field in required_fields:
                    if field not in row: row[field] = ''
                        
                new_log.append(row)
        
        write_log(new_log)
        print("Log file successfully cleaned and standardized.")

    elif not log:
        try:
            write_log([]) 
        except Exception as e:
            print(f"Failed to initialize log file: {e}")
            
    while True:
        print("\n--- The Bill Splitter ---")  
        print("1. Split a New Bill")
        print("2. Search Past Transactions")
        print("3. Edit or Delete a Transaction")
        print("4. Calculate Balances & Settle (Filter by Date Range)")
        print("5. Quit") # Reverted to 'Quit'

        choice = get_raw_input("Enter your choice (1-5): ") # Reverted to standard prompt

        if choice is None or choice.lower() == '5':
            print("Exiting program.")
            break
        
        if choice == '1':
            split_new_bill()
        elif choice == '2':
            search_log()
        elif choice == '3':
            edit_log()
        elif choice == '4':
            calculate_balances()
        else:
            print("Invalid choice. Please enter a number from 1 to 5.")

if __name__ == "__main__":
    main()
