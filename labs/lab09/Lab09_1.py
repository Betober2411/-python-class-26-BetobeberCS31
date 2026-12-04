# Starting file for LAB 9 - 1
# CS31 Course
# Carlos Farias
# Date 12/03/2026

#============================================
#     Enhance the Create Account program
#============================================
# Practice program: use a nested strings.

#
# Description: Asks the user for a full name, password, email address and
# phone number, repeating each prompt until the entry is valid. Then it
# displays a confirmation message with the phone number formatted with dots.

def main():
    # Title / greeting
    print("=" * 44)
    print("          Account Validation Program")
    print("=" * 44)
    
    # Get each entry; every function loops until the entry is valid
    full_name = get_full_name()
    password = get_password()
    email = get_email()
    phone = get_phone()
    print()

    # Build the output from the validated data
    first_name = get_first_name(full_name)
    formatted_phone = format_phone(phone)
    print(f"Hi {first_name}, thanks for creating an account.")
    print(f"We'll text your confirmation code to this number: {formatted_phone}")

    # Exit message
    print()
    print("Thank you for using the Account Validation Program. Goodbye!")

def get_full_name():
    while True:
        name = input("Enter full name:       ").strip()
        # A full name must contain at least one space (first + last name)
        if " " in name:
            return name
        else:
            print("You must enter your full name.")

def get_first_name(full_name):
    # Find the first space and slice everything before it
    index1 = full_name.find(" ")
    first_name = full_name[:index1]
    return first_name

def get_password():
    while True:
        digit = False
        cap_letter = False
        password = input("Enter password:        ").strip()
        # Check each character for a digit and an uppercase letter
        for char in password:
            if char.isdigit():
                digit = True
            elif char.isupper():
                cap_letter = True
        # Must have a digit, an uppercase letter and 8+ characters
        if digit == False or cap_letter == False or len(password) < 8:
            print(f"Password must be 8 characters or more \n"
                  f"with at least one digit and one uppercase letter.")
        else:
            return password

def get_email():
    while True:
        email = input("Enter email address:   ").strip()
        # Valid email: contains an @ sign and ends with ".com"
        if "@" in email and email.endswith(".com"):
            return email
        else:
            print("Please enter a valid email address.")

def get_phone():
    while True:
        phone = input("Enter phone number:    ").strip()
        # Remove spaces, dashes, parentheses and periods
        for char in (" ", "-", "(", ")", "."):
            phone = phone.replace(char, "")
        # Valid phone: exactly 10 characters, all of them digits
        if len(phone) == 10 and phone.isdigit():
            return phone
        else:
            print("Please enter a 10-digit phone number.")

def format_phone(phone):
    # Group the 10 digits with dots: 555.555.5555
    return f"{phone[:3]}.{phone[3:6]}.{phone[6:]}"

if __name__ == "__main__":
    main()