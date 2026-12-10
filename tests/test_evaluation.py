import unittest
from evaluate import metrics


class MetricTests(unittest.TestCase):
    def test_precision_recall_and_reciprocal_rank(self):
        self.assertEqual(metrics(['wrong','a','b'],['a','b','c']),
                         {'precision':2/3,'recall':2/3,'reciprocal_rank':1/2})

    def test_no_hits_and_negative_query(self):
        self.assertEqual(metrics([],['a'])['recall'],0)
        self.assertIsNone(metrics([],[])['recall'])


if __name__=='__main__':unittest.main()
