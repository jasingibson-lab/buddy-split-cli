# Buddy Split CLI

A Python command-line tool for splitting group expenses, tracking shared debts, and calculating optimal settlements for trips and events.

## Features
- **Flexible Splitting:** Split bills equally with options for custom tips.
- **Fuzzy Matching:** Search past transactions and edit records by typing partial names (built with dyslexic users in mind to avoid exact spelling errors).
- **Date Ranges:** Calculate balances for a specific trip or event using start and end dates.
- **Optimal Settlements:** Uses a greedy algorithm to calculate the fewest number of payments needed to settle all debts.
- **Data Integrity:** Automatically creates backups before editing records and maintains a clean CSV ledger.

## Prerequisites
- Python 3.x (Uses only the standard library, no external packages required).

## Usage
1. Clone the repository or download the files.
2. Run the script in your terminal:
   python buddy_split.py
3. Follow the on-screen menu to split a new bill, search past transactions, or settle up.

## Data Structure
The program stores data in bill_log.csv. Transactions are grouped by a unique bill_id.
## Roadmap / v2.0 Improvements
- [ ] **Multiple Ledgers:** Ability to maintain completely separate, isolated ledgers for different trips (e.g., one database for "Finger Lakes 2025", another for "Florida 2026") so balances don't bleed across events.
- [ ] **Custom Splits & Partial Payments:** Support for uneven splits and split-payer scenarios. (e.g., A $300 bill where Jay pays $200, Mike pays $100, and the remaining friends owe Jay and Mike their specific shares).
- [ ] **Detailed Summary Report:** Add a "Total Paid" vs. "Total Share" table to the balance report so users can see exactly where the final numbers come from.
- [ ] **Database Support:** Migrate from CSV storage to SQLite for better data integrity and faster lookups as the log grows.
- [ ] **Export Options:** Add a feature to export the final settlement report to PDF or Excel.
