"""Regression checks for silent/MP3 timeline control and point-cloud invariants."""
import unittest
from unittest.mock import patch
import numpy as np
from audio_clock import AudioClock
from world_execute_me_gpu import Targets
import world_execute_me_4 as story

class ClockTests(unittest.TestCase):
 def test_silent_pause_seek_resume(self):
  with patch('time.perf_counter',return_value=10) as now:
   clock=AudioClock(None);now.return_value=12
   self.assertEqual(clock.get_time(),2)
   clock.toggle_pause();now.return_value=20;self.assertEqual(clock.get_time(),2)
   clock.seek(85.2);self.assertEqual(clock.get_time(),85.2)
   clock.toggle_pause();now.return_value=21;self.assertAlmostEqual(clock.get_time(),86.2)
   clock.seek(0);self.assertEqual(clock.get_time(),0)
 def test_mp3_tail_never_returns_seek_origin(self):
  with patch('time.perf_counter',return_value=100) as now:
   clock=AudioClock(None);clock.backend='pygame';clock._offset_sec=200
   with patch('pygame.mixer.music.get_pos',return_value=11000):self.assertEqual(clock.get_time(),211)
   now.return_value=101
   with patch('pygame.mixer.music.get_pos',return_value=-1):self.assertEqual(clock.get_time(),212)
 def test_seek_failure_falls_back(self):
  clock=AudioClock(None);clock.backend='pygame'
  with patch('pygame.mixer.music.play',side_effect=RuntimeError('test')),patch('world_execute_me_4.show_warning'),patch.object(clock,'close'):
   clock.seek(90)
  self.assertEqual(clock.backend,'silent');self.assertAlmostEqual(clock.get_time(),90,places=2)
 def test_pause_seek_keeps_mixer_paused(self):
  clock=AudioClock(None);clock.backend='pygame';clock.paused=True
  with patch('pygame.mixer.music.play') as play,patch('pygame.mixer.music.pause') as pause:
   clock.seek(60);play.assert_called_once_with(start=60);pause.assert_called_once()
  self.assertEqual(clock.get_time(),60)

class StoryTests(unittest.TestCase):
 def test_full_timeline(self):
  self.assertEqual(len(story.TIMELINE),40);self.assertEqual(story.TIMELINE[0].start,0);self.assertEqual(story.TIMELINE[-1].end,212)
  for a,b in zip(story.TIMELINE,story.TIMELINE[1:]):self.assertEqual(a.end,b.start)
 def test_clouds_all_cues(self):
  targets=Targets(10000)
  for cue in story.TIMELINE:
   cloud,_=targets.frame((cue.start+cue.end)/2)
   self.assertEqual(cloud.shape,(10000,5));self.assertTrue(np.isfinite(cloud).all(),cue.scene)
   if cue.end<=14.9:self.assertEqual(float(cloud[targets.n:,2:].max()),0)

if __name__=='__main__':unittest.main(verbosity=2)
