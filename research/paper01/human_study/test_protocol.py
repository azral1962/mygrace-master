import unittest
from collections import Counter
from allocation import allocation
from analyze import analyze

def row(p,c,v,completed='1'):
    return dict(participant_id=p,condition=c,completed=completed,A1=v,A2=v,A3=v)
class Tests(unittest.TestCase):
    def test_balance(self): self.assertEqual(set(Counter((x[1],x[2]) for x in allocation(48,42)).values()),{12})
    def test_empty(self): self.assertEqual(analyze([])['complete_pairs'],0)
    def test_pairs(self): self.assertEqual(analyze([row('p','H1','3'),row('p','H2','4')])['mean_difference'],1)
    def test_missing(self): self.assertEqual(analyze([row('p','H1','3'),row('p','H2','')])['bounds_observed_participants'],[-2,2])
    def test_duplicate(self):
        with self.assertRaises(ValueError): analyze([row('p','H1','3')]*2)
    def test_rating(self):
        with self.assertRaises(ValueError): analyze([row('p','H1','6')])
    def test_failure(self): self.assertEqual(analyze([row('p','H1','3','0')])['complete_pairs'],0)
