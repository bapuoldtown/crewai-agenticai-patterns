"""
Custom Tools — Reusable tools that agents can use.
CrewAI uses the @tool decorator to make Python functions callable by agents.
"""

import json
import os
from datetime import datetime
from crewai.tools import tool

# ============================================================
# OPTION 1: Rich Knowledge Base (NO extra dependencies)
# ============================================================
# This is a much bigger KB with real, useful Kafka knowledge.
# The agent will get ACTUAL helpful answers instead of looping.

RICH_KB = {
    # --- Consumer Lag ---
    "consumer lag causes": (
        "Common causes of Kafka consumer lag spikes:\n"
        "1. Slow message processing — consumer takes too long per message (DB calls, API calls, heavy computation)\n"
        "2. Consumer rebalancing — triggered by consumer crashes, new consumers joining, or session.timeout.ms exceeded\n"
        "3. Insufficient consumers — fewer consumers than partitions means some partitions wait\n"
        "4. Network issues — high latency between consumers and brokers\n"
        "5. Broker disk full — brokers throttle when disk > 90%\n"
        "6. GC pauses — long JVM garbage collection pauses in consumer application\n"
        "7. Deserialization errors — poison pills causing retry loops\n"
        "8. max.poll.interval.ms too low — consumer gets kicked out during long processing"
    ),
    "consumer lag metrics": (
        "Key metrics to monitor consumer lag:\n"
        "1. records-lag-max — maximum lag across all partitions for a consumer group\n"
        "2. records-consumed-rate — messages consumed per second\n"
        "3. fetch-latency-avg — average time to fetch a batch\n"
        "4. commit-latency-avg — time to commit offsets\n"
        "5. last-poll-seconds-ago — time since consumer last polled (if > max.poll.interval.ms, rebalance!)\n"
        "6. assigned-partitions — how many partitions this consumer owns\n"
        "Tools: kafka-consumer-groups.sh --describe, Burrow, Kafka Lag Exporter for Prometheus"
    ),
    "consumer lag fix": (
        "How to fix consumer lag:\n"
        "1. Increase max.poll.records (default 500) to process more per poll\n"
        "2. Increase max.poll.interval.ms (default 300000) to allow longer processing\n"
        "3. Optimize processing logic — batch DB writes, async API calls\n"
        "4. Add more consumers (up to number of partitions)\n"
        "5. Increase partition count for more parallelism\n"
        "6. Use partition.assignment.strategy=cooperative-sticky to reduce rebalance impact\n"
        "7. Check for poison pills — add dead letter queue for failed messages"
    ),

    # --- Rebalancing ---
    "consumer rebalance": (
        "Kafka consumer rebalancing causes and fixes:\n"
        "Causes: consumer crash, new consumer joins, session.timeout.ms exceeded, max.poll.interval.ms exceeded, "
        "topic metadata changes, coordinator failover\n"
        "Impact: ALL consumers stop processing during rebalance (stop-the-world)\n"
        "Fix: Use CooperativeStickyAssignor (incremental rebalance), increase session.timeout.ms to 30s, "
        "increase max.poll.interval.ms to 600s, use static group membership (group.instance.id)"
    ),

    # --- mTLS / Certificates ---
    "mtls kafka": (
        "Kafka mTLS (mutual TLS) setup and troubleshooting:\n"
        "How it works: Both broker and client present certificates. Broker verifies client cert, client verifies broker cert.\n"
        "Required files: truststore.jks (CA certs), keystore.jks (client cert + private key)\n"
        "Common issues:\n"
        "1. Certificate expired — check with: keytool -list -v -keystore keystore.jks\n"
        "2. CA not trusted — truststore missing the CA that signed the other side's cert\n"
        "3. SAN mismatch — certificate Subject Alternative Name doesn't match broker hostname\n"
        "4. Wrong password — keystore or key password incorrect\n"
        "5. Certificate chain incomplete — intermediate CA missing from truststore"
    ),
    "certificate expiry": (
        "Certificate expiry detection and rotation:\n"
        "Check expiry: openssl x509 -enddate -noout -in cert.pem\n"
        "Check JKS expiry: keytool -list -v -keystore keystore.jks | grep 'Valid from'\n"
        "Rotation strategy:\n"
        "1. Monitor certs 30 days before expiry (alerting)\n"
        "2. Generate new cert from same CA\n"
        "3. Add new cert to keystore alongside old one\n"
        "4. Rolling restart brokers/clients\n"
        "5. Remove old cert after all nodes updated\n"
        "Automation: Use cert-manager, Vault PKI, or AWS ACM Private CA"
    ),
    "certificate troubleshooting": (
        "Troubleshooting SSL/TLS certificate issues in Kafka:\n"
        "1. Connection refused: Check if broker is listening on SSL port (usually 9093)\n"
        "2. Handshake failure: openssl s_client -connect broker:9093 -CAfile ca.pem\n"
        "3. UNKNOWN_SERVER_ERROR: Usually cert chain issue — check intermediate CAs\n"
        "4. SSL_HANDSHAKE_FAILURE: Client cert not signed by trusted CA\n"
        "5. Enable SSL debug: -Djavax.net.debug=ssl:handshake for detailed logs\n"
        "6. Verify cert: openssl verify -CAfile ca-chain.pem client-cert.pem"
    ),

    # --- Broker Issues ---
    "broker down": (
        "Kafka broker down — diagnosis and recovery:\n"
        "Check: broker logs in /var/log/kafka/server.log\n"
        "Common causes:\n"
        "1. Out of memory — increase JVM heap (-Xmx), check for memory leaks\n"
        "2. Disk full — check with df -h, clean old segments or increase retention\n"
        "3. ZooKeeper connection lost — check ZK health, network between broker and ZK\n"
        "4. Too many open files — increase ulimit (ulimit -n 65535)\n"
        "5. Network partition — broker isolated from cluster\n"
        "Recovery: restart broker, it will rejoin cluster and replicate missing data"
    ),
    "under replicated partitions": (
        "UnderReplicatedPartitions troubleshooting:\n"
        "Meaning: Some partition replicas are not in sync with the leader\n"
        "Check: kafka-topics.sh --describe --under-replicated-partitions\n"
        "Causes:\n"
        "1. Broker is down or slow — check broker health\n"
        "2. Network congestion — followers can't keep up with leader\n"
        "3. Disk I/O bottleneck — slow disk on follower broker\n"
        "4. Large message batches — followers fall behind during high throughput\n"
        "5. replica.lag.time.max.ms exceeded — follower declared out of sync\n"
        "Fix: check broker logs, increase replica.fetch.max.bytes, add disk IOPS, rebalance partitions"
    ),
    "disk usage": (
        "Kafka broker disk management:\n"
        "Check: df -h, du -sh /var/kafka-logs/*\n"
        "Key configs: log.retention.hours (default 168 = 7 days), log.retention.bytes, "
        "log.segment.bytes (default 1GB), log.cleanup.policy (delete or compact)\n"
        "Emergency: if disk > 90%, brokers start throttling producers\n"
        "Fix: reduce retention, delete old topics, add disk, enable compression (producer: compression.type=lz4)"
    ),

    # --- Monitoring ---
    "kafka monitoring": (
        "Key Kafka monitoring metrics:\n"
        "Broker: UnderReplicatedPartitions, ActiveControllerCount, BytesInPerSec, BytesOutPerSec, "
        "RequestHandlerAvgIdlePercent, NetworkProcessorAvgIdlePercent, LogFlushRateAndTimeMs\n"
        "Producer: record-send-rate, record-error-rate, request-latency-avg, batch-size-avg\n"
        "Consumer: records-lag-max, records-consumed-rate, fetch-latency-avg, commit-latency-avg\n"
        "Tools: JMX metrics, Prometheus + Grafana, Datadog, Confluent Control Center, Burrow (lag monitoring)"
    ),
    "kafka alerting": (
        "Recommended Kafka alerting thresholds:\n"
        "CRITICAL: UnderReplicatedPartitions > 0, ActiveControllerCount != 1, "
        "consumer lag > 10000, broker disk > 85%, OfflinePartitionsCount > 0\n"
        "WARNING: consumer lag > 1000, request latency p99 > 500ms, "
        "ISR shrink rate > 0, log flush time > 1000ms\n"
        "INFO: consumer rebalance events, broker restart, topic created/deleted"
    ),

    # --- MSK (AWS) ---
    "msk": (
        "Amazon MSK (Managed Streaming for Apache Kafka):\n"
        "Auth options: mTLS, IAM, SASL/SCRAM\n"
        "Connectivity: must be in same VPC or use VPC peering/Transit Gateway\n"
        "Common issues:\n"
        "1. Can't connect: check security groups (ports 9092/9094/9096), VPC routing\n"
        "2. IAM auth failed: check IAM policy has kafka-cluster:* permissions\n"
        "3. Broker storage full: enable auto-scaling or increase EBS volume\n"
        "4. Version upgrade: use MSK rolling update, test with staging cluster first\n"
        "5. mTLS setup: upload CA to ACM PCA, configure client with JKS/PEM"
    ),
    "msk connectivity": (
        "MSK connectivity troubleshooting:\n"
        "1. Check security groups: inbound 9092 (PLAINTEXT), 9094 (TLS), 9096 (SASL)\n"
        "2. Check VPC: client must be in same VPC or peered VPC\n"
        "3. DNS resolution: use broker endpoints from MSK console, not IP addresses\n"
        "4. Test: openssl s_client -connect <broker>:9094\n"
        "5. Check advertised.listeners matches what client can resolve\n"
        "6. Lambda: must be in VPC with NAT gateway for MSK access"
    ),

    # --- Performance ---
    "kafka performance tuning": (
        "Kafka performance optimization:\n"
        "Producer: batch.size=65536, linger.ms=10, compression.type=lz4, acks=1 (for throughput) or acks=all (for durability)\n"
        "Consumer: fetch.min.bytes=1024, max.poll.records=1000, enable.auto.commit=false (manual commit)\n"
        "Broker: num.io.threads=8, num.network.threads=3, socket.send.buffer.bytes=102400\n"
        "General: match partition count to consumer count, use SSD storage, keep messages small (<1MB)"
    ),

    # --- Configuration Errors ---
    "config error": (
        "Common Kafka configuration errors:\n"
        "1. acks=0 in production — risk of data loss\n"
        "2. replication.factor=1 — no redundancy\n"
        "3. auto.offset.reset=latest — missed messages after consumer restart\n"
        "4. enable.auto.commit=true with long processing — duplicate processing after rebalance\n"
        "5. max.message.bytes mismatch between producer, broker, and consumer\n"
        "6. Wrong security.protocol — PLAINTEXT vs SSL vs SASL_SSL\n"
        "Fix: use a config validation tool, enforce standards via GitOps"
    ),

    # --- Incident Response ---
    "incident response kafka": (
        "Kafka incident response playbook:\n"
        "1. ASSESS: What's the impact? Which topics/consumers affected?\n"
        "2. CONTAIN: Can we stop the bleeding? (pause producers, scale consumers)\n"
        "3. DIAGNOSE: Check broker logs, consumer lag, under-replicated partitions, disk, CPU\n"
        "4. FIX: Apply the fix (config change, restart, scale, cert rotation)\n"
        "5. VERIFY: Confirm lag is decreasing, no errors in logs, metrics normalizing\n"
        "6. POST-MORTEM: Document root cause, timeline, fix, prevention measures"
    ),
}
@tool("Search Knowledge Base")
def search_knowledge_base(query: str) -> str:
    """Search internal knowledge base for Kafka, MSK, mTLS, and infrastructure information.
    Use specific keywords like: consumer lag, mtls, broker down, monitoring, msk, rebalance, certificate."""
    query_lower = query.lower()
    results = []

    for key, value in RICH_KB.items():
        # Match if any word in the key appears in the query
        key_words = key.split()
        if any(word in query_lower for word in key_words):
            results.append(value)

    # Also do reverse: check if query words match any KB content
    if not results:
        query_words = query_lower.split()
        for key, value in RICH_KB.items():
            if any(word in key for word in query_words if len(word) > 3):
                results.append(value)

    if results:
        # Return max 3 most relevant results
        return "\n\n---\n\n".join(results[:3])
    else:
        return (
            f"No specific results for: '{query}'. "
            "Try keywords like: consumer lag, mtls, certificate, broker down, "
            "monitoring, rebalance, msk, performance, config error, incident response"
        )


# ============================================================
# OPTION 2: ChromaDB Vector Search (uv add chromadb)
# ============================================================
# Uncomment this and comment out Option 1's search_knowledge_base
# to use semantic search with embeddings.

# from chromadb import Client as ChromaClient
#
# # Initialize ChromaDB (in-memory, no server needed)
# chroma = ChromaClient()
# collection = chroma.get_or_create_collection("kafka_kb")
#
# # Load KB into ChromaDB (run once)
# def init_vector_kb():
#     """Load the rich KB into ChromaDB for semantic search."""
#     for i, (key, value) in enumerate(RICH_KB.items()):
#         collection.add(
#             documents=[value],
#             ids=[f"doc_{i}"],
#             metadatas=[{"topic": key}],
#         )
#     print(f"Loaded {len(RICH_KB)} docs into ChromaDB")
#
# # Call once at startup
# # init_vector_kb()
#
# @tool("Search Knowledge Base")
# def search_knowledge_base_vector(query: str) -> str:
#     """Search knowledge base using semantic vector similarity.
#     Returns the most relevant documents regardless of exact keyword match."""
#     results = collection.query(query_texts=[query], n_results=3)
#     if results and results["documents"]:
#         return "\n\n---\n\n".join(results["documents"][0])
#     return f"No results for: {query}"


# ============================================================
# OPTION 3: DuckDuckGo Web Search (uv add duckduckgo-search)
# ============================================================
# Real web search — agents can find anything on the internet.

# from duckduckgo_search import DDGS
#
# @tool("Web Search")
# def web_search(query: str) -> str:
#     """Search the internet using DuckDuckGo. Returns top 3 results.
#     Use for real-time information, documentation, Stack Overflow answers."""
#     try:
#         with DDGS() as ddgs:
#             results = list(ddgs.text(query, max_results=3))
#             if results:
#                 output = []
#                 for r in results:
#                     output.append(f"**{r['title']}**\n{r['body']}\nURL: {r['href']}")
#                 return "\n\n---\n\n".join(output)
#             return f"No web results for: {query}"
#     except Exception as e:
#         return f"Search error: {e}"


# ============================================================
# Utility Tools (always available)
# ============================================================

# ============================================================
# 📁 File Tools
# ============================================================

@tool("Read File")
def read_file(file_path: str) -> str:
    """Read the contents of a file. Useful for reading configs, logs, data files."""
    try:
        with open(file_path, "r") as f:
            return f.read()
    except FileNotFoundError:
        return f"Error: File '{file_path}' not found."
    except Exception as e:
        return f"Error reading file: {e}"


@tool("Write File")
def write_file(file_path: str, content: str) -> str:
    """Write content to a file. Creates the file if it doesn't exist."""
    try:
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w") as f:
            f.write(content)
        return f"Successfully wrote to {file_path}"
    except Exception as e:
        return f"Error writing file: {e}"

# ============================================================
# 🔍 Analysis Tools
# ============================================================

@tool("Analyze JSON")
def analyze_json(json_string: str) -> str:
    """Parse and analyze a JSON string. Returns structure summary and key insights."""
    try:
        data = json.loads(json_string)
        analysis = {
            "type": type(data).__name__,
            "top_level_keys": list(data.keys()) if isinstance(data, dict) else None,
            "item_count": len(data) if isinstance(data, (list, dict)) else None,
        }
        return json.dumps(analysis, indent=2)
    except json.JSONDecodeError as e:
        return f"Invalid JSON: {e}"

@tool("Calculate Metrics")
def calculate_metrics(numbers_csv: str) -> str:
    """Calculate basic stats from comma-separated numbers. 
    Input: '10,20,30,40,50'
    Returns: count, sum, mean, min, max."""
    try:
        nums = [float(x.strip()) for x in numbers_csv.split(",")]
        result = {
            "count": len(nums),
            "sum": sum(nums),
            "mean": round(sum(nums) / len(nums), 2),
            "min": min(nums),
            "max": max(nums),
        }
        return json.dumps(result, indent=2)
    except Exception as e:
        return f"Error: {e}. Please provide comma-separated numbers like '10,20,30'"


# ============================================================
# 🌐 Web/API Simulation Tools (replace with real APIs)
# ============================================================



@tool("Get Current Time")
def get_current_time(timezone: str = "UTC") -> str:
    """Get the current date and time. Useful for timestamping reports."""
    now = datetime.now()
    return now.strftime(f"%Y-%m-%d %H:%M:%S ({timezone})")