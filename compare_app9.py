"""Run from the app folder with other instances closed. Tests on loopback only."""

import sys, threading, tempfile, time, os
from pathlib import Path
import uvicorn
import local_ai, server, check_context9, holdout9


def run(key, model_dir, label):
    with tempfile.TemporaryDirectory() as td:
        server.DB = Path(td) / "trial.sqlite"
        os.environ["NEXA_SKIP_MODEL"] = "1"
        instance = uvicorn.Server(
            uvicorn.Config(
                server.app,
                host="127.0.0.1",
                port=18766,
                access_log=False,
                log_level="error",
            )
        )
        worker = threading.Thread(target=instance.run, daemon=True)
        worker.start()
        try:
            for _ in range(60):
                if instance.started:
                    break
                time.sleep(0.25)
            if not instance.started:
                raise RuntimeError("Port unavailable")
            local_ai.launch(key, Path(model_dir))
            if not local_ai.ready() or local_ai.active != key:
                raise RuntimeError("Wrong model")
            check_context9.run("context-" + label)
            holdout9.run("extra-" + label)
        finally:
            instance.should_exit = True
            worker.join(12)
            local_ai.close()


if __name__ == "__main__":
    Path("local").mkdir(exist_ok=True)
    run(*sys.argv[1:])
