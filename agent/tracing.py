"""OpenTelemetry tracing -> Nasiko's collector (OTLP/HTTP). Falls back to no export."""
import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

import hashlib

from opentelemetry.trace import NonRecordingSpan, SpanContext, TraceFlags, set_span_in_context

from .config import OTLP_ENDPOINT, WORKFLOW_ID

_provider = TracerProvider(resource=Resource.create({
    "service.name": "cofounder-agent",
    "process.pid": os.getpid(),  # a new pid after restart = easy before/after comparison in Nasiko
}))
if OTLP_ENDPOINT:
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    # Export every 0.5s in the background: a kill -9 loses at most the last half second of spans,
    # and an unreachable collector never slows the agent down.
    _provider.add_span_processor(BatchSpanProcessor(
        OTLPSpanExporter(endpoint=OTLP_ENDPOINT.rstrip("/") + "/v1/traces", timeout=2),
        schedule_delay_millis=500))
trace.set_tracer_provider(_provider)
tracer = trace.get_tracer("cofounder-agent")


# Every span of the workflow, before AND after a crash, joins ONE trace whose id is derived
# from the workflow id. In Nasiko you see a single trace with two process.pid values:
# the steps before the kill, then the steps after the restart, and no step twice.
_h = hashlib.sha256(WORKFLOW_ID.encode()).hexdigest()
_root = SpanContext(trace_id=int(_h[:32], 16), span_id=int(_h[32:48], 16), is_remote=True,
                    trace_flags=TraceFlags(TraceFlags.SAMPLED))
workflow_trace = set_span_in_context(NonRecordingSpan(_root))
