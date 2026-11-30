import re

def Login():
   for _ in range(3):
       user = input("Enter your phone number :> ")
       if not re.match(r"[\d\+]+$", user):
           print("Invalid phone number")
           continue
       pw = input("Enter 4 digit code received by SMS :> ")
       if not re.match(r"\d{4}$", pw):
           print("BAD pin code NNNN")
           continue
       return user  # OK we have a good login
   print("Login Failed")
   raise Exception("Login Failed")
