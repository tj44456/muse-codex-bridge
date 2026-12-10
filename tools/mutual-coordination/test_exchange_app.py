import queue
import threading
import unittest
from exchange_app import Window


class PauseDuringInspection(unittest.TestCase):
    def test_pause_is_not_dropped_by_busy_receipt_read(self):
        window = Window.__new__(Window)
        window.events = queue.Queue()
        window.busy = False
        window.active = 0
        started, release, paused = threading.Event(), threading.Event(), threading.Event()
        class Board:
            def pause(self):
                paused.set()
                return {'enabled': False}
        window.board = Board()
        def inspect():
            started.set()
            release.wait(5)
            return {'inspection':'finished'}
        try:
            window.background(inspect)
            self.assertTrue(started.wait(2))
            window.action('pause')
            self.assertTrue(paused.wait(2), 'Pause was lost while inspection was busy')
            self.assertEqual(window.active,2)
            self.assertFalse(release.is_set())
            self.assertEqual(window.events.get(timeout=2),{'enabled':False})
        finally:
            release.set()
        self.assertEqual(window.events.get(timeout=2),{'inspection':'finished'})


if __name__=='__main__':
    unittest.main()
