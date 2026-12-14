import sys
import os
arg = sys.argv
def find_file(path, goal):
    try:
        lst = os.listdir(path)
    except (PermissionError, OSError):
        return "File Not Found"
    if goal in lst:
        return os.path.join(path,goal)
    for file in lst:
        new_path = os.path.join(path,file)
        if os.path.isdir(new_path):
            result = find_file(new_path,goal)
            if result != "File Not Found":
                return result
            
    return "File Not Found"

        


def main():
    if len(arg) == 3:
        path = find_file(arg[2],arg[1])
    elif len(arg) == 2:
        path = find_file("C:\\" ,arg[1])
    else:
        print("Error")
        sys.exit(1)
    if path == "File Not Found":
        print(path)
        sys.exit(1)
    os.execv(sys.executable, [sys.executable, f'"{path}"'])
if __name__ == "__main__":
    main()