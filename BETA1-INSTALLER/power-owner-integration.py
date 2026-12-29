"""Exact-source transformation for the currently installed Owner."""

OWNER_HOOK = '''
    def _tick_power_readback(self, fd, command_pending):
        now = self.reader.clock()
        hb = self.reader.messages.get('HEARTBEAT')
        safe = (self.reader.state == 'READING' and hb is not None
                and 0 <= now-hb[0] < 1 and not hb[1].base_mode & 128
                and hb[1].custom_mode == 4 and self.reader.source == (1, 1)
                and os.path.isfile('/run/ugv-disarm-policy/inhibit'))
        if self.power_readback is None and safe and now >= self.power_check_at:
            self.power_check_at = now + 1
            try:
                marker = os.open('/run/ugv-beta1-power-readback', os.O_RDONLY | os.O_NOFOLLOW)
                with os.fdopen(marker, 'r', encoding='ascii') as file:
                    info = os.fstat(file.fileno())
                    pid, started, expiry = file.read(128).split()
                with open('/proc/self/stat', encoding='ascii') as proc:
                    start = proc.read().rsplit(')', 1)[1].split()[19]
                if (info.st_uid == 0 and not info.st_mode & 0o022 and int(pid) == os.getpid()
                        and started == start and time.monotonic() < float(expiry)):
                    self.power_readback = PowerReadback(self.reader.source,
                                                        self.reader.heartbeat_safety_serial)
            except (OSError, ValueError):
                pass
        job = self.power_readback
        if job is None or job.done:
            return False

        def send(message):
            packet = message.pack(self.encoder)
            if self.write(fd, packet) != len(packet):
                raise OSError('Partial power readback request')
            self.encoder.seq = (self.encoder.seq + 1) % 256

        job.tick(now, source=self.reader.source, epoch=self.reader.heartbeat_safety_serial,
                 fresh_disarmed=safe, command_pending=command_pending,
                 request_parameter=lambda target, name: send(
                     mav.MAVLink_param_request_read_message(*target, name.encode('ascii'), -1)),
                 request_version=lambda target: send(mav.MAVLink_command_long_message(
                     *target, mav.MAV_CMD_REQUEST_MESSAGE, 0,
                     mav.MAVLINK_MSG_ID_AUTOPILOT_VERSION, 0, 0, 0, 0, 0, 0)))
        return True

'''


def patch_diagnostics(raw):
    source = raw.decode()
    edits = (
        ("from collections import deque\n",
         "from collections import deque\nfrom stop_latch_test.power_readback import PowerReadback\n"),
        ("        self.queue = deque(self.requested)\n        self.attempted=[];",
         "        self.queue = deque(self.requested)\n"
         "        self.power_readback = None\n        self.power_check_at = 0\n        self.attempted=[];"),
        ("    def tick(self,fd,command_pending=False):\n",
         OWNER_HOOK + "    def tick(self,fd,command_pending=False):\n"),
        ("            if not self.queue or self.fault or command_pending:return\n",
         "            if self._tick_power_readback(fd, command_pending):\n                return\n"
         "            if not self.queue or self.fault or command_pending:return\n"),
        ("            if self.brake_rc_state != 'DISABLED':\n                self._observe_brake_rc_interval(k, msg)\n",
         "            if self.power_readback is not None and k in ('PARAM_VALUE', 'AUTOPILOT_VERSION'):\n"
         "                self.power_readback.observe(now, source=(msg.get_srcSystem(), msg.get_srcComponent()),\n"
         "                    epoch=self.reader.heartbeat_safety_serial, kind=k,\n"
         "                    value=msg.param_value if k == 'PARAM_VALUE' else msg.flight_sw_version,\n"
         "                    name=str(msg.param_id) if k == 'PARAM_VALUE' else None)\n"
         "            if self.brake_rc_state != 'DISABLED':\n                self._observe_brake_rc_interval(k, msg)\n"),
        ("                        diagnostic_requests_attempted=list(self.attempted),query_fault=self.fault,\n",
         "                        diagnostic_requests_attempted=list(self.attempted),query_fault=self.fault,\n"
         "                        power_readback=(dict(done=self.power_readback.done,\n"
         "                            results=dict(self.power_readback.results)) if self.power_readback else None),\n"),
    )
    for index, (old, new) in enumerate(edits):
        if source.count(old) != 1:
            raise RuntimeError(f"REFUSE_OWNER_PATCH_ANCHOR_{index}")
        source = source.replace(old, new)
    return source.encode()
