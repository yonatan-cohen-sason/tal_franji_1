import sys
import os
arg = sys.argv
def handle_3(path, goal):
    lst= os.listdir(path)
    if lst == [goal]:
        return "found"
    for i in lst:
        handle_3()


def main():
    if len(arg) == 3:
        print(handle_3(arg[2],arg[1]))
    elif len(arg) == 2:
        print(handle_3(os.listdir("C:\\"),arg[1]))
    else:
        print("Error")

if __name__ == "__main__":
    main()