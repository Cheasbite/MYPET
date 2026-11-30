"""
=================================
    delete.py
================================

This file is the "Delete records" feature.

How it works (4 steps):
    1. FIND     - the user finds the records using the same search options as the Search feature
    2. CHOOSE   - the user types the ID(s) to delete, for example:   3     or     1,4,6     or     all
    3. CONFIRM  - the app shows what will be deleted and asks "Are you sure?"
    4. DELETE   - only if the user typed "y", the records will be removed from the database

Be careful: deleting is permanent. There is no undo!

This file re-uses functions from search.py (ask_search_choice, find_records, show_results ...),
so we don't have to write the same code twice.
"""

import sqlite3

from app import checkdb
from util import colors, clear
from . import search    # "search" is our own file: app/funcs/search.py

# ---------------------------------------------------------------
# SETTINGS (change these if you need to)
# ---------------------------------------------------------------
WRITE_DB = checkdb.db_abs_path    # the real database file (write mode, because deleting changes it)
ALL_KEYWORD = "all"               # what the user types to delete everything that was listed
ID_QUESTION = "Type the ID(s) to delete (like 3 or 1,4,6), 'all' for everything listed, or press Enter to cancel: "
# ---------------------------------------------------------------


# ---------------------------------------------------------------
# THE MAIN FUNCTION (main.py calls this one)
# ---------------------------------------------------------------
def delete_menu():
    # Note: main.py has already checked that the database has records before calling this.

    clear.clear()
    colors.cprint("Delete records", "YELLOW")
    print()
    print("First, find the record(s) you want to delete.")

    # ----- Step 1: FIND the records -----
    choice = search.ask_search_choice()

    if choice == search.OPTION_BACK:
        return

    rows = search.find_records(choice)

    # None means: the user typed nothing, or there was an error (a message was already printed)
    if rows is None:
        search.wait_for_enter()
        return

    print()
    # The part that matches your search is printed in green (same as in the Search feature)
    search.show_results(rows, search.column_for_choice(choice))

    if len(rows) == 0:
        print()
        search.wait_for_enter()
        return

    # ----- Step 2: CHOOSE which ids to delete -----
    print()
    text = input(ID_QUESTION).strip()

    if text == "":
        cancel()
        return

    if text.lower() == ALL_KEYWORD:
        # take the id (the first value, row[0]) of every row we listed
        ids = []
        for row in rows:
            ids.append(row[0])
    else:
        ids = read_ids(text)

        if ids is None:     # the user typed something wrong (a message was already printed)
            search.wait_for_enter()
            return

    # Ask the database which of those ids really exist
    records = get_records(ids)

    if records is None:     # database error (a message was already printed)
        search.wait_for_enter()
        return

    # Warn about ids that don't exist
    found_ids = []
    for record in records:
        found_ids.append(record[0])

    for one_id in ids:
        if one_id not in found_ids:
            colors.cprint(f"ID {one_id} doesn't exist, so it will be skipped.", "YELLOW")

    if len(records) == 0:
        print("Nothing to delete.")
        search.wait_for_enter()
        return

    # ----- Step 3: CONFIRM -----
    print()
    colors.cprint(f"You are about to PERMANENTLY delete {len(records)} record(s):", "RED")
    search.show_table(records)
    print()

    answer = input("Are you sure? Type y to delete (anything else cancels): ").strip().lower()

    if answer != "y" and answer != "yes":
        cancel()
        return

    # ----- Step 4: DELETE -----
    deleted = delete_from_database(found_ids)

    if deleted is not None:
        colors.cprint(f"Deleted {deleted} record(s).", "GREEN")

    search.wait_for_enter()


# ---------------------------------------------------------------
# SMALL HELPERS
# ---------------------------------------------------------------
def read_ids(text):
    """
    Turn what the user typed into a list of numbers.

        "3"       becomes  [3]
        "1,4,6"   becomes  [1, 4, 6]
        "1, 4"    becomes  [1, 4]      (spaces are fine)

    Returns None (after printing a message) if the text is not made of numbers.
    """
    ids = []

    for part in text.split(","):
        part = part.strip()

        # isdigit() is True only for whole numbers like "12" (not "abc", "-3" or "1.5")
        if not part.isdigit():
            colors.cprint("Please type ids like 3 or 1,4,6 (whole numbers separated by commas).", "RED")
            return None

        number = int(part)

        if number not in ids:       # skip duplicates, e.g. "3,3"
            ids.append(number)

    return ids


def get_records(ids):
    """
    Look up the records that have these ids. Returns a list of rows, or None on error.

    For 3 ids, the SQL looks like:  WHERE id IN (?,?,?)
    The "?" marks are filled in safely by the database (see find_records in search.py).
    """
    question_marks = ",".join(["?"] * len(ids))     # 3 ids become "?,?,?"

    return search.run_query("WHERE id IN (" + question_marks + ")", ids)


def delete_from_database(ids):
    """Permanently delete the records with these ids. Returns how many were deleted (or None on error)."""
    question_marks = ",".join(["?"] * len(ids))

    connection = None
    try:
        connection = sqlite3.connect(WRITE_DB)
        cursor = connection.cursor()
        cursor.execute("DELETE FROM Records WHERE id IN (" + question_marks + ")", ids)

        # Nothing is really saved until we commit!
        connection.commit()

        return cursor.rowcount      # how many rows were deleted

    except sqlite3.Error as error:
        colors.cprint("Could not delete: " + str(error), "RED")
        return None

    finally:
        # "finally" always runs, so the connection is always closed
        if connection is not None:
            connection.close()


def cancel():
    print("Cancelled. Nothing was deleted.")
    search.wait_for_enter()
