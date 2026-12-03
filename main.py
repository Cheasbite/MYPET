"""
=================================
    main.py
================================

    The central that runs the entire program.
    It stitches all the functions from other file and run it here.

    Note:
        Your LSP may complains about errors.
        Ignore them, the program works fine without issues.

        Just remember to run it as:
        ```sh
        python3 -m main
        ```
"""
# This is where our main program will be that wrap the entire system
# Basically it's the central hub to run the entire system
from app import checkdb, checkAI
from util import colors, selector, clear
from datetime import date
from app.funcs.summarize import basic_summary, summary_with_AI
from app.funcs.search import search_menu
from app.funcs.delete import delete_menu
import re
import sqlite3

# run this once on run
checkdb.check_db_exists()

# Does AI exist? (Local model and Gemini only for now)
AI_EXIST = bool(checkAI.check_AI_exist())

# get the current date
today = date.today()

step_statements = [
    "Add a new record",
    "Search records",
    "Summarize your records",
    "Delete records",
    "Exit"
]

# Tasks start here
while True:
    colors.cprint("""
___  ____   _______ _____ _____
|  \\/  \\ \\ / / ___ \\  ___|_   _|
| .  . |\\ V /| |_/ / |__   | |
| |\\/| | \\ / |  __/|  __|  | |
| |  | | | | | |   | |___  | |
\\_|  |_/ \\_/ \\_|   \\____/  \\_/
    """, 'RED')
    colors.cprint(" MY Personal Expense Tracker", "YELLOW")

    print()

    # Always initially checking for whether the database has values
    # Might not be true, be sure to update this when you ADD or DELETE
    db_has_value = checkdb.check_db_has_values()
    try:
        print("Please choose an operation from below using the ", end='')
        colors.cprint("arrow key", "YELLOW")

        # The first step:
        step = selector.arrow_selector(step_statements)
        #add record
        if step == step_statements[0]:
            clear.clear()

            # name of the record
            name = ""
            while True:
                name = input("Enter Record's Name: ")
                if name.isalpha() and len(name) > 0: break

                colors.cprint("Name must be a non-empty string containing only letters!", "RED")

            default_types = ["Grocery", "Utility", "Subscription", "Custom Type"]
            print("Select Record's Type")

            # The type of the record
            types = selector.arrow_selector(default_types)

            if types == "Custom Type":
                while True:
                    types = input("Enter Record's Type: ")
                    if types.isalpha() and len(types) > 0: break

                    colors.cprint("Type must be a non-empty string containing only letters!", "RED")

            # How much it costs
            expense = 0
            while True:
                try:
                    expense = float(input("Enter Record's Expense: "))
                    if expense < 0:
                        raise AssertionError
                    break
                except ValueError:
                    colors.cprint("Enter a valid number!", "RED")
                except AssertionError:
                    colors.cprint("Expense cannot be less than 0!", "RED")
                except Exception as e:
                    colors.cprint("Error", "RED")

            # How many times you have to pay
            default_frequency = ["Daily", "Weekly", "Monthly", "Custom Frequency"]
            print("Select Record's Frequency")
            frequency = selector.arrow_selector(default_frequency)
            started_date = None
            if frequency == "Custom Frequency":
                while True:
                    try:
                        frequency = input("Enter Record's Frequency (integer [d or w]): ")
                        if frequency == "": raise AssertionError("Frequency cannot be empty!")

                        match = re.findall(r"(\d+)\s*([A-Za-z])?", frequency)
                        if not match: raise AssertionError("Please enter a valid frequency (e.g. 2 d, 3 w)!")
                        fmatch = match[0]
                        number, day= fmatch[0], fmatch[1]
                        if number == "0": raise AssertionError("Frequency cannot be 0!")
                        if day not in ["d", "w", ""]: raise AssertionError("Please enter a valid frequency (e.g. 2 d, 3 w)!")

                        if day == "w" :
                            if number == "1": frequency = "Weekly"
                            else: frequency = number + " Weeks"
                        if day in ["d", ""]:
                            if number == "1": frequency = "Daily"
                            else: frequency = number + " Days"
                        break

                    except ValueError:
                        colors.cprint("Enter a valid date!", "RED")
                    except AssertionError as e:
                        colors.cprint(f"{e}", "RED")
                    except Exception as e:
                        colors.cprint(f"Error, {e}", "RED")

            # When did the record starts
            while True:
                start_date = input("Enter Record's Start Date (YYYY-MM-DD): ")
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", start_date):
                    colors.cprint("Enter a valid date in YYYY-MM-DD format!", "RED")
                    continue

                try:
                    started_date = date.fromisoformat(start_date)
                except ValueError:
                    colors.cprint("Enter a valid date in YYYY-MM-DD format!", "RED")
                    continue

                if started_date > today:
                    colors.cprint("Start date cannot be in the future!", "RED")
                    continue
                break

            elapsed_days = (today - started_date).days
            print(f"Time since the start date: {elapsed_days} days.")

            started_at = (started_date or today).strftime("%Y-%m-%d 00:00:00")
            con = None
            try:
                con = sqlite3.connect(checkdb.record_db_dir)
                con.execute(
                    """
                    INSERT INTO Records (name, type, expense, frequency, started_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (name, types, expense, frequency, started_at),
                )
                con.commit()
                colors.cprint("Record added successfully!", "GREEN")
                getKey = input(f"Continue? ({colors.COLORS["GREEN"]}Y{colors.COLORS["RESET"]}/n): ")
                if getKey and getKey.lower()[0] == 'n': exit(0)
            except sqlite3.Error as e:
                if con is not None:
                    con.rollback()
                colors.cprint(f"Error while saving record: {e}", "RED")
            finally:
                if con is not None:
                    con.close()

        # SEARCH
        if step == step_statements[1]:
            clear.clear()

            if not db_has_value:
                colors.cprint("Nothing to search!", "RED")
                continue

            search_menu()

        # DELETE
        if step == step_statements[3]:
            clear.clear()

            if not db_has_value:
                colors.cprint("Nothing to delete!", "RED")
                continue

            delete_menu()

        # SUMMARY
        if step == step_statements[2]:
            clear.clear()

            if not db_has_value:
                colors.cprint("Nothing to summarize!", "RED")
                continue

            if AI_EXIST:
                print("A model provider was detected. You can choose to use them.")
                providers = [p.capitalize() for p in checkAI.check_AI_exist()]

                get_summary_opt = selector.arrow_selector([*providers, "Basic Summary", "Back"])

                if get_summary_opt == "Back":
                    clear.clear()
                    continue

                if get_summary_opt != "Basic Summary":
                    s = summary_with_AI(get_summary_opt)

                    if s == -1 or s == 0: continue

                clear.clear()
                basic_summary(today=today)

            else: basic_summary(today=today)

        if step == "Exit": exit(0)

        clear.clear()

    except KeyboardInterrupt:
        exit(0)

