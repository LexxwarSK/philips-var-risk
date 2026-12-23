# Historical VaR and shortfall for the inputs on the Dashboard
import numpy as np
ret = xl("Engine!C6:C1756")[0].astype(float).to_numpy()
conf, window, position = xl("Confidence"), int(xl("Window")), xl("Position")
r = ret[-window:]
var = -np.quantile(r, 1 - conf)
es = -r[r <= -var].mean()
[round(var * position), round(es * position)]
