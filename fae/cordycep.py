"""Drives Cordycep.CLI.exe from the launcher.

Cordycep takes commands as startup arguments and then reads more commands from
stdin. After every command it prints "Enter command:", so we send a command and
wait for that prompt to know it finished.
"""
import queue, re, subprocess, sys, threading, time
from pathlib import Path

PROMPT = re.compile(rb"Enter command:\s*$")
ANSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")


class CordycepError(RuntimeError):
    pass


class CordycepSession:
    def __init__(self, cordycep_dir, on_output=None, exe_name="Cordycep.CLI.exe"):
        self.dir = Path(cordycep_dir)
        self.exe = self.dir / exe_name
        self.on_output = on_output or (lambda line: None)
        self.proc = None
        self._chunks = queue.Queue()
        self.last_output = ""

    # -- startup -----------------------------------------------------------
    def start(self, handler, game_dir, locale_prefix="eng_", load_common=True, timeout=1800):
        """Same as RunMW7.bat: sethandler mw7 init "<HQ>" setlocaleprefix eng_ loadcommonfiles."""
        if not self.exe.is_file():
            raise CordycepError(f"Cordycep not found: {self.exe}")
        game_dir = str(game_dir).rstrip("\\/")
        args = [str(self.exe), "sethandler", handler, "init", game_dir, "setlocaleprefix", locale_prefix]
        if load_common:
            args.append("loadcommonfiles")
        return self._spawn(args, timeout)

    def start_raw(self, args, timeout=600):
        """Starts with arbitrary arguments (e.g. for tests)."""
        return self._spawn([str(self.exe), *args], timeout)

    def _spawn(self, args, timeout):
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self.proc = subprocess.Popen(args, cwd=self.dir, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, bufsize=0, creationflags=flags)
        threading.Thread(target=self._reader, daemon=True).start()
        return self._wait_prompt(timeout)

    def _reader(self):
        while True:
            chunk = self.proc.stdout.read(4096)
            if not chunk:
                self._chunks.put(None)
                return
            self._chunks.put(chunk)

    # -- commands -----------------------------------------------------------
    def send(self, command, timeout=1800):
        """Sends a command and returns everything printed up to the next prompt."""
        if not self.running:
            raise CordycepError("Cordycep is not running")
        self.proc.stdin.write(command.encode("utf-8") + b"\r\n")
        self.proc.stdin.flush()
        return self._wait_prompt(timeout)

    def load(self, fastfile):           return self.send(f'load "{fastfile}"')
    def load_wildcard(self, pattern):   return self.send(f'loadwc "{pattern}"')
    def list_loaded(self):              return self.send("listloaded")

    def dump(self, game_exe, timeout=3600):
        """Dumps the game exe (game and Steam must be closed). Starts Cordycep just for this and
        closes it after, so the next start loads the game with the new dump."""
        seen = []
        log = self.on_output
        self.on_output = lambda line: (seen.append(line), log(line))
        try:
            return self.start_raw(["dump", str(game_exe)], timeout)
        except CordycepError:
            # some builds quit by themselves once the dump is written: that is a success if it said
            # something first (a silent code 0 means another Cordycep was already open)
            if self.proc is not None and self.proc.returncode == 0 and any(l.strip() for l in seen):
                return "\n".join(seen)
            raise
        finally:
            self.on_output = log
            self.close()

    def _wait_prompt(self, timeout):
        start, buf, pending = time.monotonic(), b"", b""
        while True:
            if time.monotonic() - start > timeout:
                raise CordycepError("Cordycep timed out; check Log.txt")
            try:
                chunk = self._chunks.get(timeout=0.2)
            except queue.Empty:
                if self.proc.poll() is not None and self._chunks.empty():
                    raise CordycepError(f"Cordycep exited (code {self.proc.returncode}); check Log.txt")
                continue
            if chunk is None:
                # output closed: the process is gone (code 0 = another Cordycep is already open)
                try:
                    code = self.proc.wait(timeout=5)
                except Exception:
                    code = None
                if code is not None:
                    raise CordycepError(f"Cordycep exited (code {code}); check Log.txt")
                raise CordycepError("Cordycep exited before finishing; check Log.txt")
            chunk = ANSI.sub(b"", chunk)
            buf += chunk
            pending += chunk
            *lines, pending = pending.split(b"\n")
            for line in lines:
                self.on_output(line.decode("utf-8", "replace").rstrip("\r"))
            if PROMPT.search(buf):
                self.last_output = buf.decode("utf-8", "replace")
                errors = [l for l in self.last_output.splitlines() if "[ERROR" in l or "ERROR" in l[:12]]
                if errors:
                    self.on_output("(errors) " + " | ".join(errors[-3:]))
                return self.last_output

    # -- shutdown -------------------------------------------------------------
    @property
    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def close(self):
        if not self.running:
            return
        # Cordycep has no "exit" command: unload everything and end the process.
        try:
            self.send("deinit", timeout=60)
        except Exception:
            pass
        self.proc.terminate()
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
