"""Non-durable optional observations are dispatched only after game commit."""
from contextvars import ContextVar
from functools import wraps
import logging
from queue import Queue, Full
from threading import Lock, Thread

_pending=ContextVar('product_measurements_after_commit',default=None)

class MeasurementDispatcher:
    def __init__(self,sink,on_loss,*,capacity=128):
        self.sink=sink;self.on_loss=on_loss;self.queue=Queue(maxsize=capacity)
        self._lock=Lock();self._started=False

    def submit(self,*measurement):
        with self._lock:
            if not self._started:
                Thread(target=self._run,name='product-measurements',daemon=True).start()
                self._started=True
        try:self.queue.put_nowait(measurement);return True
        except Full:self.on_loss();return False

    def _run(self):
        while True:
            measurement=self.queue.get()
            try:self.sink(*measurement)
            except Exception:self.on_loss()
            finally:self.queue.task_done()

def defer_measurement(player_id,event_type,dimensions,*,identity=None):
    queue=_pending.get()
    if queue is not None:
        queue.append((player_id,event_type,dict(dimensions),identity))

def after_commit(function,dispatch):
    @wraps(function)
    def observed(*args,**kwargs):
        queue=_pending.get();outer=queue is None
        if outer:queue=[]
        checkpoint=len(queue);token=_pending.set(queue)
        try:
            result=function(*args,**kwargs)
        except BaseException:
            del queue[checkpoint:]
            raise
        finally:
            _pending.reset(token)
        if outer:
            for measurement in queue:
                try:dispatch(*measurement)
                except Exception:
                    # No player, request, deck, receipt or error text in logs.
                    logging.getLogger(__name__).warning('Optional product measurement unavailable')
        return result
    return observed
