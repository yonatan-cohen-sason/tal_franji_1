class HTML:
    def __init__(self, tag):
        self.tag = tag

    def __enter__(self):
        print(f"<{self.tag}>")
        return 

    def __exit__(self,ignore1,ignore2,ignore3):
        print(f"</{self.tag}>")
        return 


with HTML("html"):
    with HTML("head"):
        with HTML("title"):
            print("my page")
    with HTML("body"):
        with HTML("H1"):
            print("my page content")

# must print this output:
# <html>
# <head>
# <title> My page</title>
# </head>
# <body>
# <H1>my page content</H1>
# </body>
# </head>
# </html>
