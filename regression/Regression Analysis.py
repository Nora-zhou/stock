import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import matplotlib.pyplot as plt

data = pd.read_excel(os.path.join(os.path.dirname(__file__), '..', 'Data', 'Housing.xlsx'))
print(data)

x = data['House Size (sq.ft.)']
y = data['House Price']

plt.scatter(x, y)
plt.axis([0, 2500, 0, 1500000])
plt.ylabel("House Price")
plt.xlabel('House Size (sq.ft.)')
# plt.show()

X1 = sm.add_constant(x)
reg = sm.OLS(y, X1).fit()

a=reg.summary()
print(a)
