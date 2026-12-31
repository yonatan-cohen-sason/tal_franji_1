# def make_lookup(dict):
#     def function (x):
#         if x in dict:
#             return dict[x]
#         return None
#     return function

# print(list(map(make_lookup({0: "Zero", 1: "wahad", 3: "San"}),  range(5))))


# function annotation

def twice(f):
    print("Annotation Called!")
    def tmp(*args, **kwargs):
        v = f(*args, **kwargs)
        return v + v
    return tmp

@twice
def avg(*args):
    return float(sum(args)) / len(args)


print(avg(3, 4, 5, 6))
print(avg(9,10,11))