import os

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

def make_provider() -> TracerProvider:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    if endpoint:
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        exporter = OTLPSpanExporter(endpoint=endpoint)
    else:
        exporter = ConsoleSpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider

def traced_agent_call(tracer: trace.Tracer, query: str) -> str:
    with tracer.start_as_current_span("agent.process") as span:
        span.set_attribute("app.input_length", len(query))
        with tracer.start_as_current_span("agent.mock_model") as model_span:
            model_span.set_attribute("app.model_stub", True)
            return f"Response to: {query}"

if __name__ == "__main__":
    provider = make_provider()
    try:
        traced_agent_call(provider.get_tracer("training.agent"), "Synthetic question")
    finally:
        provider.shutdown()
