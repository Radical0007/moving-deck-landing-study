"""The only changed controller inputs are explicitly privileged current-state interfaces."""
from io8 import FRESH,KEEP,ZERO_COV,ZERO_AGE,TRUE_MPC

def apply_true_interface(method,current_truth,periodic_shadow):
    if method in (FRESH,TRUE_MPC):
        return (*current_truth,0.,0.)
    sigma,age=periodic_shadow[3:5]
    if method==KEEP:
        return (*current_truth,sigma,age)
    if method==ZERO_COV:
        return (*current_truth,0.,age)
    if method==ZERO_AGE:
        return (*current_truth,sigma,0.)
    raise ValueError("Privileged interface not registered")
