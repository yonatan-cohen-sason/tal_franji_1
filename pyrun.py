import sys
import os
arg = sys.argv
def handle_3(path, goal):
    lst= os.listdir(path)
    if goal in lst:
        return path
    for file in lst:
        new_path = os.path.join(path,file)
        if os.path.isdir(new_path):
            handle_3(new_path,goal)
    return "File Not Found"

        


def main():
    if len(arg) == 3:
        print(handle_3(arg[2],arg[1]))
    elif len(arg) == 2:
        print(handle_3(os.listdir("C:\\"),arg[1]))
    else:
        print("Error")
        sys.exit(1)

if __name__ == "__main__":
    main()