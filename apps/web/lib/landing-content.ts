// Bilingual content for the landing page. Keys are stable; both locales must
// stay in sync. Persian copy is RTL; English copy is LTR.

export type Locale = "fa" | "en";

export type LandingCopy = {
  meta: { title: string; description: string };
  nav: {
    features: string;
    phases: string;
    howToUse: string;
    pricing: string;
    faq: string;
    signIn: string;
    getStarted: string;
    switchTo: string;
  };
  hero: {
    eyebrow: string;
    title: string;
    titleAccent: string;
    subtitle: string;
    primaryCta: string;
    secondaryCta: string;
    badges: string[];
  };
  trust: {
    title: string;
    items: { title: string; body: string }[];
  };
  features: {
    title: string;
    subtitle: string;
    items: { title: string; body: string; tag: string }[];
  };
  phases: {
    title: string;
    subtitle: string;
    items: {
      number: string;
      name: string;
      tagline: string;
      points: string[];
    }[];
  };
  agents: {
    title: string;
    subtitle: string;
    items: { name: string; role: string; body: string }[];
  };
  howToUse: {
    title: string;
    subtitle: string;
    steps: { step: string; title: string; body: string; cta?: string }[];
  };
  security: {
    title: string;
    subtitle: string;
    items: { title: string; body: string }[];
  };
  pricing: {
    title: string;
    subtitle: string;
    perMonth: string;
    free: string;
    cta: string;
    plans: {
      code: string;
      name: string;
      price: number;
      blurb: string;
      features: string[];
      featured?: boolean;
    }[];
  };
  faq: {
    title: string;
    items: { q: string; a: string }[];
  };
  cta: {
    title: string;
    body: string;
    primary: string;
    secondary: string;
  };
  footer: {
    rights: string;
    docs: string;
    github: string;
  };
};

export const CONTENT: Record<Locale, LandingCopy> = {
  fa: {
    meta: {
      title: "AI-DevOps — اتوماسیون کامل چرخهٔ DevOps با ایجنت‌های هوش مصنوعی",
      description:
        "پلتفرم چندمستاجره‌ای که با ایجنت‌های هوش مصنوعی کل چرخهٔ DevOps شرکت شما را از Plan تا Operate خودکار می‌کند.",
    },
    nav: {
      features: "امکانات",
      phases: "چرخهٔ کامل",
      howToUse: "نحوهٔ استفاده",
      pricing: "تعرفه",
      faq: "پرسش‌ها",
      signIn: "ورود",
      getStarted: "ساخت کارگاه",
      switchTo: "EN",
    },
    hero: {
      eyebrow: "Multi-tenant · Agent-first DevOps",
      title: "تمامِ چرخهٔ DevOps شما را",
      titleAccent: "ایجنت‌های هوش مصنوعی می‌چرخانند",
      subtitle:
        "از پلن‌گذاری و code review گرفته تا build، deploy، مانیتور و runbook خودکار — همه در یک workspace ایزولهٔ اختصاصی برای شرکت شما.",
      primaryCta: "رایگان شروع کنید",
      secondaryCta: "ورود",
      badges: [
        "ایزولاسیون کامل بین مشتری‌ها",
        "هفت فاز چرخهٔ DevOps",
        "ایجنت‌های قابل auditـ",
      ],
    },
    trust: {
      title: "ساخته شده برای تیم‌هایی که جدی هستند",
      items: [
        {
          title: "ایزولاسیون چندلایه",
          body: "DB schema جدا، Kubernetes namespace جدا، bucket جدا و KMS key جدا برای هر شرکت.",
        },
        {
          title: "open و قابل audit",
          body: "هر اجرای ایجنت با input، گام‌ها و output ذخیره می‌شود — هیچ جعبهٔ سیاهی نیست.",
        },
        {
          title: "آماده برای production",
          body: "Rate limiting، security headers، SSO شرکتی، billing و backup روزانه.",
        },
      ],
    },
    features: {
      title: "همه‌چیز برای DevOps در یک پلتفرم",
      subtitle:
        "دیگر نیازی به وصله کردن ده‌ها ابزار مختلف نیست. ایجنت‌های ما با هم هماهنگ کار می‌کنند.",
      items: [
        {
          tag: "Plan",
          title: "PlannerAgent",
          body: "از ticket یا spec می‌خواند و یک نقشهٔ اجرای فاز به فاز با وابستگی‌ها می‌سازد.",
        },
        {
          tag: "Code",
          title: "ReviewAgent",
          body: "هر pull request را بازبینی می‌کند، نقاط ضعف امنیتی و کیفیت کد را گزارش می‌دهد و کامنت می‌گذارد.",
        },
        {
          tag: "Build",
          title: "BuildAgent",
          body: "تشخیص خودکار زبان، ساخت ایمیج، اجرای تست و انتشار آرتیفکت‌ها در رجیستری شما.",
        },
        {
          tag: "Deploy",
          title: "DeployAgent",
          body: "استراتژی‌های rolling / blue-green / canary، با human-in-the-loop برای محیط prod.",
        },
        {
          tag: "Operate",
          title: "MonitorAgent",
          body: "اتصال به Prometheus و Loki، dedup هشدارها بر اساس fingerprint و route خودکار به runbook.",
        },
        {
          tag: "Resolve",
          title: "IncidentAgent",
          body: "اجرای runbook روی namespace همان شرکت، ثبت timeline، و resolve خودکار incident در صورت موفقیت.",
        },
      ],
    },
    phases: {
      title: "هفت فاز یکپارچه",
      subtitle: "از اولین خط کد تا runbook خودکار در production — همه در یک workflow.",
      items: [
        {
          number: "۱",
          name: "Foundation",
          tagline: "اسکلت چندمستاجره",
          points: [
            "schema-per-tenant در Postgres",
            "namespace-per-tenant در Kubernetes (NetworkPolicy default-deny)",
            "bucket-per-tenant در S3/MinIO با Fernet KMS",
            "احراز هویت JWT با tenant claim",
          ],
        },
        {
          number: "۲",
          name: "Plan & Code",
          tagline: "Planner + Review",
          points: [
            "PlannerAgent برای spec→tasks",
            "اتصال GitHub با OAuth و webhook signed",
            "ReviewAgent با کامنت خودکار روی PR",
            "ذخیرهٔ findings ساختاریافته",
          ],
        },
        {
          number: "۳",
          name: "RBAC & Members",
          tagline: "تیم و دسترسی",
          points: [
            "نقش‌های viewer / member / admin / owner",
            "دعوت‌نامه با لینک امضاشده",
            "محافظت endpoint با require_role",
            "صفحهٔ /team برای مدیریت اعضا",
          ],
        },
        {
          number: "۴",
          name: "Build & Test",
          tagline: "BuildAgent",
          points: [
            "تشخیص خودکار زبان (py/node/go/...)",
            "اجرا روی Kubernetes Job ایزوله",
            "آپلود لاگ و آرتیفکت به bucket",
            "trigger خودکار از push و PR",
          ],
        },
        {
          number: "۵",
          name: "Release & Deploy",
          tagline: "DeployAgent",
          points: [
            "استراتژی‌های rolling / blue-green / canary",
            "human-in-the-loop برای prod",
            "rollback تک‌کلیک",
            "صفحهٔ /environments",
          ],
        },
        {
          number: "۶",
          name: "Operate & Monitor",
          tagline: "Monitor + Incident",
          points: [
            "Prometheus + Loki با fallback synthetic در dev",
            "MonitorAgent با dedup روی fingerprint",
            "IncidentAgent با اجرای runbook",
            "نوتیف Slack و باز کردن GitHub issue",
          ],
        },
        {
          number: "۷",
          name: "Hardening",
          tagline: "آمادهٔ سازمان",
          points: [
            "audit log کامل از همهٔ اکشن‌ها",
            "SSO سازمانی (OIDC) per-tenant",
            "billing با plan و usage tracking",
            "backup روزانهٔ schema → S3",
            "rate limiting و security headers",
          ],
        },
      ],
    },
    agents: {
      title: "ایجنت‌هایی که با هم کار می‌کنند",
      subtitle:
        "هر ایجنت یک LangGraph است با ورودی، گام‌های واضح و خروجی قابل replay.",
      items: [
        {
          name: "PlannerAgent",
          role: "نقشه‌ریز",
          body: "spec را به taskهای کوچک تقسیم می‌کند و وابستگی‌ها را می‌چیند.",
        },
        {
          name: "ReviewAgent",
          role: "بازبین کد",
          body: "روی diff کار می‌کند، قانون‌ها را بررسی و کامنت ساختاریافته می‌گذارد.",
        },
        {
          name: "BuildAgent",
          role: "سازنده",
          body: "ایمیج می‌سازد، تست می‌گیرد، آرتیفکت تحویل می‌دهد.",
        },
        {
          name: "DeployAgent",
          role: "منتشرکننده",
          body: "استراتژی پخش را اجرا می‌کند و health را پیش از promote بررسی می‌کند.",
        },
        {
          name: "MonitorAgent",
          role: "ناظر",
          body: "هشدارها را dedup و route می‌کند، تصمیم می‌گیرد runbook اجرا شود یا نه.",
        },
        {
          name: "IncidentAgent",
          role: "حل‌کنندهٔ حادثه",
          body: "runbook را روی namespace شما اجرا و timeline incident را پر می‌کند.",
        },
      ],
    },
    howToUse: {
      title: "چطور شروع کنیم؟",
      subtitle: "کمتر از ده دقیقه از signup تا اولین deploy خودکار.",
      steps: [
        {
          step: "۱",
          title: "ساخت workspace شرکتی",
          body: "ایمیل کاری و یک slug برای شرکتتان وارد کنید. ما schema، namespace، bucket و key اختصاصی می‌سازیم.",
          cta: "ساخت workspace",
        },
        {
          step: "۲",
          title: "اتصال GitHub",
          body: "از تنظیمات Integrations روی GitHub کلیک کنید. webhook signed و OAuth خودش وصل می‌شود — repo را انتخاب کنید.",
        },
        {
          step: "۳",
          title: "اولین Code Review خودکار",
          body: "یک PR باز کنید. ReviewAgent خودکار روی head_sha اجرا می‌شود و کامنت می‌گذارد. می‌توانید findings را در صفحهٔ /reviews ببینید.",
        },
        {
          step: "۴",
          title: "اولین Build و Test",
          body: "از /builds یک run تازه trigger کنید یا منتظر push بعدی بمانید. BuildAgent زبان را تشخیص می‌دهد و در یک K8s Job ایزوله اجرا می‌کند.",
        },
        {
          step: "۵",
          title: "Deploy به محیط",
          body: "از /environments یک محیط بسازید (dev/staging/prod) و استراتژی پخش (rolling/blue-green/canary) را انتخاب کنید. برای prod approval لازم می‌شود.",
        },
        {
          step: "۶",
          title: "اتصال Prometheus و Slack",
          body: "URL Prometheus و Loki را در env بگذارید (یا dev mode synthetic استفاده کنید). یک webhook Alertmanager به /v1/alerts/ingest وصل کنید.",
        },
        {
          step: "۷",
          title: "ساخت Runbook",
          body: "از /monitoring یک runbook با match (مثلاً alertname=HighErrorRate) و steps (kubectl rollout restart) بسازید. MonitorAgent برای هشدار critical خودکار IncidentAgent را اجرا می‌کند.",
        },
        {
          step: "۸",
          title: "تنظیم SSO و دعوت تیم",
          body: "از /settings/sso پروایدر OIDC شرکت را وصل کنید. از /team دعوت‌نامه بفرستید — اولین login خود کاربر را با role member می‌سازد.",
        },
      ],
    },
    security: {
      title: "امنیت و انطباق",
      subtitle: "از روز اول روی production فکر شده.",
      items: [
        {
          title: "ایزولاسیون منطقی و فیزیکی",
          body: "schema، namespace، bucket و KMS key مجزا برای هر شرکت. NetworkPolicy default-deny بین namespaceها.",
        },
        {
          title: "Audit همه‌چیز",
          body: "هر اکشن state-changing با actor، resource، payload و IP در audit_logs همان tenant ثبت می‌شود.",
        },
        {
          title: "Rate limiting و security headers",
          body: "محدودسازی per-user/IP در دو سطح (دقیقه‌ای و burst) + HSTS، X-Frame-Options، Permissions-Policy.",
        },
        {
          title: "Backup روزانه",
          body: "pg_dump از schema هر tenant، gzip و آپلود به bucket مخصوص backup. restore فقط برای operator.",
        },
        {
          title: "SSO سازمانی",
          body: "OIDC per-tenant — Okta، Auth0، Azure AD یا Google Workspace شرکت خودتان را وصل کنید.",
        },
        {
          title: "Secret management",
          body: "credentialها با Fernet مشتق‌شده از MASTER_KEK + tenant_id رمز می‌شوند. هیچ secretـی plain نمی‌ماند.",
        },
      ],
    },
    pricing: {
      title: "تعرفه‌های شفاف",
      subtitle: "هر زمان خواستید پلن را تغییر دهید.",
      perMonth: "ماهانه",
      free: "رایگان",
      cta: "شروع",
      plans: [
        {
          code: "free",
          name: "Free",
          price: 0,
          blurb: "مناسب پروژهٔ اول و تیم‌های کوچک",
          features: [
            "۲۰۰ اجرای ایجنت در ماه",
            "۳۰۰ دقیقه build در ماه",
            "۳ عضو تیم",
            "Code review + Build + ۱ environment",
          ],
        },
        {
          code: "team",
          name: "Team",
          price: 99,
          blurb: "برای تیم‌هایی که هر روز deploy می‌کنند",
          featured: true,
          features: [
            "هر چیز Free",
            "۵٬۰۰۰ اجرای ایجنت در ماه",
            "۵٬۰۰۰ دقیقه build",
            "۱۵ عضو تیم",
            "DeployAgent + Monitor + Incident",
            "SSO (OIDC)",
          ],
        },
        {
          code: "enterprise",
          name: "Enterprise",
          price: 499,
          blurb: "برای سازمان‌هایی که SLA و audit می‌خواهند",
          features: [
            "هر چیز Team",
            "اجرای ایجنت نامحدود",
            "build نامحدود",
            "۲۰۰ عضو تیم",
            "Audit export + Backup/DR",
            "پشتیبانی اولویت‌دار",
            "SAML SSO",
          ],
        },
      ],
    },
    faq: {
      title: "پرسش‌های پرتکرار",
      items: [
        {
          q: "آیا داده‌های ما با مشتری‌های دیگر قاطی می‌شود؟",
          a: "خیر. هر شرکت یک schema مستقل در Postgres، یک namespace مستقل در Kubernetes، یک bucket مستقل و کلید رمزنگاری اختصاصی دارد. تمام queryها با SET search_path روی schema همان tenant بسته می‌شوند.",
        },
        {
          q: "می‌توانم on-prem نصب کنم؟",
          a: "بله، در پلن Enterprise. ما Helm chart می‌دهیم تا روی کلاستر خود سازمان نصب شود. از Postgres ۱۶ و Kubernetes ۱.۲۸+ پشتیبانی می‌کنیم.",
        },
        {
          q: "از چه مدل‌های هوش مصنوعی استفاده می‌کنید؟",
          a: "به‌صورت پیش‌فرض از مدل‌های OpenAI و Anthropic. می‌توانید کلید خودتان را بگذارید یا روی self-hosted (Llama, Qwen) سوییچ کنید.",
        },
        {
          q: "اگر runbook اشتباه اجرا شود چه؟",
          a: "هر runbook روی namespace همان tenant با ServiceAccount محدود اجرا می‌شود. لاگ کامل در incident.runbook_logs ذخیره و در صورت شکست، incident باز می‌ماند تا اپراتور بررسی کند.",
        },
        {
          q: "آیا code شما خصوصی می‌ماند؟",
          a: "بله. کد فقط در Build Job داخل namespace شما clone می‌شود. هیچ‌وقت روی سرورهای ما ذخیره نمی‌شود.",
        },
      ],
    },
    cta: {
      title: "آماده‌اید چرخهٔ DevOps را روی autopilot بگذارید؟",
      body: "ساخت workspace رایگان است و کارت بانکی نمی‌خواهد.",
      primary: "ساخت workspace",
      secondary: "مشاهدهٔ مستندات",
    },
    footer: {
      rights: "همهٔ حقوق محفوظ است",
      docs: "مستندات",
      github: "GitHub",
    },
  },
  en: {
    meta: {
      title: "AI-DevOps — Automate your full DevOps lifecycle with AI agents",
      description:
        "A multi-tenant platform where AI agents run your entire DevOps loop — Plan, Code, Build, Deploy, Operate — inside your private isolated workspace.",
    },
    nav: {
      features: "Features",
      phases: "Lifecycle",
      howToUse: "How it works",
      pricing: "Pricing",
      faq: "FAQ",
      signIn: "Sign in",
      getStarted: "Create workspace",
      switchTo: "FA",
    },
    hero: {
      eyebrow: "Multi-tenant · Agent-first DevOps",
      title: "Your entire DevOps loop,",
      titleAccent: "run by AI agents",
      subtitle:
        "From planning and code review to build, deploy, monitoring and automatic runbooks — all inside one private workspace dedicated to your company.",
      primaryCta: "Get started free",
      secondaryCta: "Sign in",
      badges: [
        "Full tenant isolation",
        "Seven-phase lifecycle",
        "Auditable agents",
      ],
    },
    trust: {
      title: "Built for teams that ship",
      items: [
        {
          title: "Layered isolation",
          body: "Dedicated DB schema, Kubernetes namespace, storage bucket and KMS key — one set per company.",
        },
        {
          title: "Open and auditable",
          body: "Every agent run is captured with input, steps and output. No black boxes.",
        },
        {
          title: "Production-ready",
          body: "Rate limiting, security headers, enterprise SSO, billing, and daily backups out of the box.",
        },
      ],
    },
    features: {
      title: "Everything DevOps in one place",
      subtitle:
        "No more stitching ten tools together. Our agents are designed to coordinate.",
      items: [
        {
          tag: "Plan",
          title: "PlannerAgent",
          body: "Reads tickets or specs and produces a phased execution map with dependencies.",
        },
        {
          tag: "Code",
          title: "ReviewAgent",
          body: "Reviews every PR, surfaces security and quality findings, and posts structured comments.",
        },
        {
          tag: "Build",
          title: "BuildAgent",
          body: "Auto-detects language, builds the image, runs tests, and ships artifacts to your registry.",
        },
        {
          tag: "Deploy",
          title: "DeployAgent",
          body: "Rolling, blue-green or canary strategies, with human-in-the-loop gating for production.",
        },
        {
          tag: "Operate",
          title: "MonitorAgent",
          body: "Hooks into Prometheus and Loki, dedups alerts by fingerprint, routes them to runbooks.",
        },
        {
          tag: "Resolve",
          title: "IncidentAgent",
          body: "Executes runbooks inside your namespace, records a timeline, and auto-resolves on success.",
        },
      ],
    },
    phases: {
      title: "Seven phases, one workflow",
      subtitle: "From the first commit to a fully automated runbook in production.",
      items: [
        {
          number: "1",
          name: "Foundation",
          tagline: "Multi-tenant skeleton",
          points: [
            "Schema-per-tenant in Postgres",
            "Namespace-per-tenant in Kubernetes (default-deny NetworkPolicy)",
            "Bucket-per-tenant in S3/MinIO with Fernet KMS",
            "JWT authentication with tenant claim",
          ],
        },
        {
          number: "2",
          name: "Plan & Code",
          tagline: "Planner + Review",
          points: [
            "PlannerAgent turns specs into tasks",
            "GitHub OAuth + signed webhooks",
            "ReviewAgent posts comments on PRs",
            "Structured findings stored per review",
          ],
        },
        {
          number: "3",
          name: "RBAC & Members",
          tagline: "Team and access",
          points: [
            "viewer / member / admin / owner roles",
            "Signed invitation links",
            "Endpoint protection via require_role",
            "/team page for membership management",
          ],
        },
        {
          number: "4",
          name: "Build & Test",
          tagline: "BuildAgent",
          points: [
            "Auto language detection (py/node/go/...)",
            "Runs in an isolated Kubernetes Job",
            "Logs and artifacts uploaded to bucket",
            "Triggered automatically from push and PR",
          ],
        },
        {
          number: "5",
          name: "Release & Deploy",
          tagline: "DeployAgent",
          points: [
            "Rolling / blue-green / canary",
            "Human-in-the-loop for production",
            "One-click rollback",
            "/environments page",
          ],
        },
        {
          number: "6",
          name: "Operate & Monitor",
          tagline: "Monitor + Incident",
          points: [
            "Prometheus + Loki with synthetic dev fallback",
            "Fingerprint-based alert dedup",
            "IncidentAgent runs runbooks safely",
            "Slack notify + GitHub issue auto-open",
          ],
        },
        {
          number: "7",
          name: "Hardening",
          tagline: "Enterprise-ready",
          points: [
            "Full audit log of every action",
            "Per-tenant OIDC SSO",
            "Billing with plan and usage tracking",
            "Daily schema backups to S3",
            "Rate limiting and security headers",
          ],
        },
      ],
    },
    agents: {
      title: "Agents that work together",
      subtitle:
        "Each agent is a LangGraph with explicit input, steps and replayable output.",
      items: [
        {
          name: "PlannerAgent",
          role: "Planner",
          body: "Breaks specs into small, dependency-aware tasks.",
        },
        {
          name: "ReviewAgent",
          role: "Code reviewer",
          body: "Reads diffs, applies your rules, posts structured comments.",
        },
        {
          name: "BuildAgent",
          role: "Builder",
          body: "Builds images, runs tests, ships artifacts.",
        },
        {
          name: "DeployAgent",
          role: "Releaser",
          body: "Rolls out using your strategy, watches health before promoting.",
        },
        {
          name: "MonitorAgent",
          role: "Watcher",
          body: "Dedupes and routes alerts, decides whether to invoke a runbook.",
        },
        {
          name: "IncidentAgent",
          role: "Incident responder",
          body: "Runs runbooks in your namespace and writes the incident timeline.",
        },
      ],
    },
    howToUse: {
      title: "How to get started",
      subtitle: "Less than ten minutes from signup to your first automated deploy.",
      steps: [
        {
          step: "1",
          title: "Create a company workspace",
          body: "Provide your work email and a slug for your company. We provision a dedicated schema, namespace, bucket and key.",
          cta: "Create workspace",
        },
        {
          step: "2",
          title: "Connect GitHub",
          body: "Open Integrations and click GitHub. OAuth and signed webhooks wire themselves up — pick the repo and you're done.",
        },
        {
          step: "3",
          title: "First automatic code review",
          body: "Open a PR. ReviewAgent runs against head_sha and posts a comment automatically. See findings on /reviews.",
        },
        {
          step: "4",
          title: "First build and test",
          body: "Trigger a run from /builds or wait for the next push. BuildAgent detects the language and runs the build inside an isolated K8s Job.",
        },
        {
          step: "5",
          title: "Deploy to an environment",
          body: "Create dev/staging/prod from /environments and pick a strategy (rolling, blue-green, canary). Production requires explicit approval.",
        },
        {
          step: "6",
          title: "Wire up Prometheus and Slack",
          body: "Set PROMETHEUS_URL / LOKI_URL (or use synthetic dev mode). Point an Alertmanager webhook at /v1/alerts/ingest.",
        },
        {
          step: "7",
          title: "Author a runbook",
          body: "From /monitoring create a runbook with a label match (e.g. alertname=HighErrorRate) and steps (kubectl rollout restart). MonitorAgent triggers IncidentAgent automatically for critical alerts.",
        },
        {
          step: "8",
          title: "Configure SSO and invite the team",
          body: "From /settings/sso plug in your OIDC provider. From /team send invites — first SSO login auto-provisions a member-level user.",
        },
      ],
    },
    security: {
      title: "Security and compliance",
      subtitle: "Production-grade from day one.",
      items: [
        {
          title: "Logical and physical isolation",
          body: "Separate schema, namespace, bucket and KMS key per company. Default-deny NetworkPolicy between namespaces.",
        },
        {
          title: "Audit everything",
          body: "Every state-changing action records actor, resource, payload and IP into the tenant's audit_logs table.",
        },
        {
          title: "Rate limiting and headers",
          body: "Per-user/IP throttling on minute and burst windows, plus HSTS, X-Frame-Options, Permissions-Policy.",
        },
        {
          title: "Daily backups",
          body: "pg_dump per tenant schema, gzipped and uploaded to a tenant-specific backup bucket. Restores are operator-only.",
        },
        {
          title: "Enterprise SSO",
          body: "Per-tenant OIDC — connect Okta, Auth0, Azure AD or Google Workspace.",
        },
        {
          title: "Secret management",
          body: "Credentials are encrypted with Fernet keys derived from MASTER_KEK + tenant_id. No secret stored in plaintext.",
        },
      ],
    },
    pricing: {
      title: "Transparent pricing",
      subtitle: "Switch plans whenever you need.",
      perMonth: "/ month",
      free: "Free",
      cta: "Start",
      plans: [
        {
          code: "free",
          name: "Free",
          price: 0,
          blurb: "Great for your first project and small teams",
          features: [
            "200 agent runs / month",
            "300 build minutes / month",
            "3 seats",
            "Code review + Build + 1 environment",
          ],
        },
        {
          code: "team",
          name: "Team",
          price: 99,
          blurb: "For teams that ship every day",
          featured: true,
          features: [
            "Everything in Free",
            "5,000 agent runs / month",
            "5,000 build minutes",
            "15 seats",
            "DeployAgent + Monitor + Incident",
            "OIDC SSO",
          ],
        },
        {
          code: "enterprise",
          name: "Enterprise",
          price: 499,
          blurb: "For organizations that need SLA and audit",
          features: [
            "Everything in Team",
            "Unlimited agent runs",
            "Unlimited build minutes",
            "200 seats",
            "Audit export + Backup / DR",
            "Priority support",
            "SAML SSO",
          ],
        },
      ],
    },
    faq: {
      title: "Frequently asked questions",
      items: [
        {
          q: "Could our data ever be mixed with another customer's?",
          a: "No. Each company gets its own Postgres schema, its own Kubernetes namespace, its own bucket, and its own encryption key. Every query runs after SET search_path to that tenant's schema.",
        },
        {
          q: "Can we run on-prem?",
          a: "Yes, on the Enterprise plan. We provide a Helm chart that runs on your own cluster. We support Postgres 16 and Kubernetes 1.28+.",
        },
        {
          q: "Which AI models do you use?",
          a: "By default OpenAI and Anthropic. Bring your own keys, or switch to self-hosted models (Llama, Qwen) at any time.",
        },
        {
          q: "What if a runbook misbehaves?",
          a: "Each runbook runs in your tenant namespace with a scoped ServiceAccount. Full logs are persisted on the incident, and on failure the incident stays open for an operator to review.",
        },
        {
          q: "Does my code stay private?",
          a: "Yes. Code is only checked out inside Build Jobs in your own namespace. It never lands on our servers.",
        },
      ],
    },
    cta: {
      title: "Ready to put your DevOps loop on autopilot?",
      body: "Creating a workspace is free and doesn't require a credit card.",
      primary: "Create workspace",
      secondary: "Read the docs",
    },
    footer: {
      rights: "All rights reserved",
      docs: "Docs",
      github: "GitHub",
    },
  },
};
