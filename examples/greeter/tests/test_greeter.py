import unittest
from src.greeter import greet


class Greeting(unittest.TestCase):
    def test_regular_name(self):
        self.assertEqual(greet("Ada"), "Hello, Ada!")
