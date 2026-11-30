# file: userpass.py
import re

def Login():
   for _ in range(3):
       user = input("Enter your username :> ")
       if not re.match(r"\w+", user):
           print("Invalid username")
           continue
       pw = input("Enter password :> ")
       if len(pw) < 1 or user[0] != pw[0]:
           print("Password does not match")
           continue
       return user  # OK we have a good login
   print("Login Failed")
   raise Exception("Login Failed")


