"""WebSocket entry point: one harness.solve call per task connection."""

import harness
import taskbridge

if __name__ == "__main__":
    taskbridge.run(harness.solve)
