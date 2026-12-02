/**
 * Curated real-world workflow presets and Gemini model registry for AI Prompt & Style Mixer Arena.
 */

export const FORMAT_OPTIONS = [
  'Bullet Points',
  'Markdown Table',
  'Step-by-Step Guide',
  'Single Paragraph',
  'Strict JSON',
];

export const MODELS = [
  {
    id: 'gemini-3.5-flash-lite',
    name: 'Gemini 3.5 Flash Lite',
    tag: 'Default • Ultra Low Latency',
    context: '1M tokens',
    pricing: '$0.075 / $0.30 per 1M',
    description: 'Primary high-efficiency lightweight streaming model designed for sub-100ms conversational responsiveness and cost efficiency.',
  },
  {
    id: 'gemini-3.1-flash-lite',
    name: 'Gemini 3.1 Flash Lite',
    tag: 'Secondary Lite',
    context: '1M tokens',
    pricing: '$0.075 / $0.30 per 1M',
    description: 'Secondary lightweight streaming model tuned for predictable low-latency responses and baseline comparisons.',
  },
  {
    id: 'gemini-3.8-flash',
    name: 'Gemini 3.8 Flash',
    tag: 'Capable & Fast',
    context: '1M tokens',
    pricing: '$0.15 / $0.60 per 1M',
    description: 'Next-gen multimodal workhorse optimized for high-frequency streaming, complex reasoning, and coding (auto-falls back to 3.5 Flash Lite on 503).',
  },
  {
    id: 'gemini-4-hydrogen',
    name: 'Gemini 4 Hydrogen',
    tag: 'Frontier Flagship',
    context: '2M tokens',
    pricing: '$1.50 / $7.50 per 1M',
    description: 'Frontier flagship model for complex multi-step reasoning, deep code audits, and nuanced synthesis.',
  },
];

export const WORKFLOW_PRESETS = [
  {
    id: 'customer_escalation',
    title: 'Customer Support Escalation',
    shortTitle: 'Customer Support',
    icon: '🎧',
    category: 'Operations & Churn Prevention',
    badge: 'Tier-2 Support',
    description: 'Customer demanding a full refund 45 days past a strict 30-day window. Direct policy enforcement vs. Empathetic de-escalation with credit compromise.',
    sharedPrompt: `Customer Message:
"I bought your Pro Annual Plan 45 days ago and I have barely used it. Your website was confusing, and I demand a full immediate refund of $240 to my credit card today or I will dispute this charge with my bank and leave negative reviews everywhere."

Company Policy Guidelines:
- Strict 30-day money-back guarantee window.
- Tier-2 agents can authorize up to 50% account credit or a 3-month free extension with 1-on-1 onboarding.`,
    variantA: {
      name: 'Variant A: Direct Policy Enforcer',
      model: 'gemini-3.5-flash-lite',
      persona: 'You are a strict Customer Operations Lead adhering uncompromisingly to company terms of service.',
      tone: 'Formal & Firm',
      output_format: 'Bullet Points',
      target_word_limit: 120,
      temperature: 0.2,
      prompt: 'Respond to the customer stating the refund policy directly using clear bullet points. Offer no unapproved concessions.',
    },
    variantB: {
      name: 'Variant B: Empathetic De-escalator',
      model: 'gemini-3.5-flash-lite',
      persona: 'You are a Senior Customer Success Manager specializing in de-escalating high-churn risk accounts with empathy.',
      tone: 'Warm & Empathetic',
      output_format: 'Step-by-Step Guide',
      target_word_limit: 180,
      temperature: 0.5,
      prompt: 'Acknowledge the customer\'s frustration warmly, explain the 30-day boundary gently, and present a 50% credit compromise and 1-on-1 onboarding session as a 3-step resolution.',
    },
  },
  {
    id: 'code_reviewer',
    title: 'Senior Code Reviewer',
    shortTitle: 'Code Reviewer',
    icon: '💻',
    category: 'Engineering & AppSec',
    badge: 'SQLi & O(n²)',
    description: 'Python database handler with an intentional f-string SQL injection vulnerability and an O(n²) nested loop bottleneck. Socratic mentoring vs. Security Auditor Table.',
    sharedPrompt: `\`\`\`python
def fetch_and_process_user_records(db_connection, user_filter, organization_id):
    # Query users matching input filter
    query = f"SELECT id, username, email FROM users WHERE org_id = {organization_id} AND status = '{user_filter}'"
    cursor = db_connection.cursor()
    cursor.execute(query)
    users = cursor.fetchall()

    # For each user, scan all audit events to count user actions
    cursor.execute(f"SELECT user_id, action, timestamp FROM audit_logs WHERE org_id = {organization_id}")
    all_logs = cursor.fetchall()

    results = []
    for u in users:
        user_actions = [log for log in all_logs if log[0] == u[0]]
        results.append({"user": u[1], "action_count": len(user_actions)})
    return results
\`\`\``,
    variantA: {
      name: 'Variant A: Socratic Mentor',
      model: 'gemini-3.5-flash-lite',
      persona: 'You are a Principal Software Architect who mentors senior engineers via first-principles inquiry and pedagogical guidance.',
      tone: 'Inquisitive & Pedagogical',
      output_format: 'Step-by-Step Guide',
      target_word_limit: 240,
      temperature: 0.4,
      prompt: 'Guide the author to discover the security vulnerability and quadratic performance bottleneck using targeted Socratic questions and step-by-step reasoning.',
    },
    variantB: {
      name: 'Variant B: Security Auditor',
      model: 'gemini-3.5-flash-lite',
      persona: 'You are an uncompromising AppSec Compliance Auditor who identifies CVE-class vulnerabilities with zero ambiguity.',
      tone: 'Critical & Exhaustive',
      output_format: 'Markdown Table',
      target_word_limit: 200,
      temperature: 0.1,
      prompt: 'Produce a vulnerability and performance audit table detailing: Issue, Severity (CVSS), Exploit Vector / Complexity, and Fixed Code.',
    },
  },
  {
    id: 'content_repurposer',
    title: 'Content Repurposer',
    shortTitle: 'Content Repurposer',
    icon: '✍️',
    category: 'Product Marketing',
    badge: 'v2.8.0-rc3 Release',
    description: 'Transform raw technical infrastructure release notes into an Executive Stakeholder Brief vs. a punchy Developer Launch Thread.',
    sharedPrompt: `Raw Engineering Release Notes (v2.8.0-rc3):
- Migrated user session caching from Redis Cluster to Cloudflare Workers KV edge cache.
- Sharded Postgres billing database into 8 logical tenant nodes using Citus.
- Replaced legacy SSE polling with bi-directional WebSockets, cutting P99 latency from 850ms to 62ms.
- Resolved memory leak in Prometheus metrics exporter daemon.`,
    variantA: {
      name: 'Variant A: Executive Stakeholder Brief',
      model: 'gemini-3.5-flash-lite',
      persona: 'You are a Chief Technology Officer writing an executive status briefing for non-technical board members.',
      tone: 'Strategic & Business-Oriented',
      output_format: 'Bullet Points',
      target_word_limit: 140,
      temperature: 0.3,
      prompt: 'Translate these technical changes into business metrics (cost savings, uptime, customer satisfaction, global reliability) using high-impact bullet points.',
    },
    variantB: {
      name: 'Variant B: Developer Launch Thread',
      model: 'gemini-3.5-flash-lite',
      persona: 'You are a Staff Developer Advocate who writes viral, highly engaging developer release threads.',
      tone: 'Punchy, Technical & Enthusiastic',
      output_format: 'Step-by-Step Guide',
      target_word_limit: 220,
      temperature: 0.8,
      prompt: 'Draft a punchy 4-part developer announcement thread detailing the architectural migration with code insights and engineering trade-offs.',
    },
  },
];
