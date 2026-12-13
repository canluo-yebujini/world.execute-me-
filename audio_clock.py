"""Audio clock fixes isolated from the preserved legacy renderer."""
import time
import pygame
import world_execute_me_4 as legacy

class AudioClock(legacy.AudioSyncEngine):
    def __init__(self,path):
        self._last_media=0.;self._last_tick=time.perf_counter()
        super().__init__(path)
    def get_time(self):
        if self.paused:return self._paused_at
        now=time.perf_counter()
        if self.backend=='pygame':
            position=pygame.mixer.music.get_pos()
            if position>=0:
                self._last_media=min(212.,self._offset_sec+position/1000)
                self._last_tick=now
                return self._last_media
            # MP3 tail may end before 212; never jump back to the seek offset.
            return min(212.,self._last_media+now-self._last_tick)
        return super().get_time()
    def seek(self,sec):
        sec=max(0.,min(211.95,sec))
        self._last_media=sec;self._last_tick=time.perf_counter()
        self._offset_sec=sec;self._paused_at=sec;self._clock_anchor=self._last_tick
        try:
            if self.backend=='pygame':
                pygame.mixer.music.play(start=sec)
                if self.paused:pygame.mixer.music.pause()
            elif self.backend=='winmm':
                self._mci(f'play {self._mci_alias} from {int(sec*1000)}')
                if self.paused:self._mci(f'pause {self._mci_alias}')
        except Exception as exc:
            self.close();self.backend='silent'
            self.audio_error=f'Audio seek failed; continuing with silent clock: {exc}'
            legacy.show_warning('Audio seek / 静音计时',self.audio_error)
