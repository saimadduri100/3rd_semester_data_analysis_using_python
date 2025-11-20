# print(10,20,30,40,50,sep='\n')
# print(10,20,30,40,50,sep='\nSanthosh\n',end ='\nSanthosh')
# print('\nsbjhcwebuw')

# # for i in range (1,1000):
# #     print(i,end=' ')

# a=(int(input()))
# b=(int(input()))
# print("Sum of {} and {} is: {}".format(a,b,a+b))
# print(f"Sum of {a} and {b} is:{a+b}")

# side=10
# area =side*side
# perimeter=4*side
# print(f"Area of a square with side value {side} is {area}")
# print(f"Perimeterof a square side with value {side} is {perimeter}")

# a,b= map(int ,input().split())
# print(a+b)
# x=2.4561
# print(x)
# print(f'{x:.2f}')

# r= range(7,100,7)
# for i in r:
#     print(i)
# r=range(1000,1,-5)
# for i in r:
#     print(i)

# r= range(1000,0,-10)
# for i in r:
#     print(i,end=' ')

# set1={"alice","alice","Alice","bob","Bob"}
# print(len(set1))
# import math
# print(math.lcm(6,5))

# val = 97
# print(chr(val))
# print(chr(128035)+chr(128536)+chr(129535)) 
# print(ord('🧿'))
# print(chr(129535))

# for i in range(3077,3123):
#     print(chr(i),end=' ')
# print(chr(128060)+chr(128054)+chr(128037))

import random
n=random.randint(1,100)
lst=[random.randint(-1000,1000) for i in range(n)]
print(n)
print(*lst)