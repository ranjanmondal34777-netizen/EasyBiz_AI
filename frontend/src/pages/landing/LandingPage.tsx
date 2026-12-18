import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ModalPortal } from "../../components/common/ModalPortal";
import { warmupBackendHealth } from "../../utils/warmup";

const LOGIN_URL = "/login";
const SIGNUP_URL = "/register";

const displayFont = "font-['Syne',sans-serif]";
const focusRing =
  "focus-visible:outline focus-visible:outline-4 focus-visible:outline-offset-2 focus-visible:outline-[#FF5C8A]";
const container = "mx-auto max-w-6xl px-5 sm:px-8";
const pillBtn = `inline-block rounded-full px-7 py-3.5 text-center font-bold transition-transform hover:scale-[1.02] active:scale-[0.99] ${focusRing}`;
const demoCard =
  "rounded-[2rem] bg-white p-5 text-[#24123A] shadow-lg shadow-[#24123A]/15 sm:p-7";

const PRODUCTS: [string, number, string][] = [
  ["Atta 5 kg", 260, "🌾"],
  ["Toor dal 1 kg", 160, "🫘"],
  ["Oil 1 L", 140, "🛢️"],
  ["Tea 250 g", 120, "🍵"],
  ["Sugar 1 kg", 48, "🧂"],
  ["Soap", 35, "🧼"],
];

const formatINR = (amount: number) => `₹${amount.toLocaleString("en-IN")}`;

function ShopSkyline() {
  const awnings = ["#FF5C8A", "#2EC4A6", "#FFB000", "#6C5CE7", "#FF7A45", "#2D9CDB"];
  return (
    <svg
      viewBox="0 0 1200 220"
      preserveAspectRatio="xMidYMax slice"
      className="block h-40 w-full sm:h-56"
      aria-hidden="true"
    >
      {awnings.map((color, idx) => {
        const x = idx * 200;
        const top = idx % 2 ? 40 : 70;
        return (
          <g key={color}>
            <rect x={x + 8} y={top} width="184" height={220 - top} rx="10" fill="#3A2159" />
            <rect x={x + 30} y={top + 14} width="140" height="24" rx="12" fill="#FFF4E0" />
            {[0, 1, 2, 3, 4].map((scallop) => (
              <path
                key={scallop}
                d={`M${x + 8 + scallop * 36.8} 112h36.8v22a18.4 16 0 0 1-36.8 0z`}
                fill={scallop % 2 ? "#FFF4E0" : color}
              />
            ))}
            <rect x={x + 28} y="158" width="60" height="62" rx="6" fill="#FFD76A" />
            <rect x={x + 108} y="158" width="64" height="40" rx="6" fill="#FFD76A" />
            {[0, 1, 2].map((jar) => (
              <circle key={jar} cx={x + 120 + jar * 20} cy="188" r="8" fill={color} />
            ))}
          </g>
        );
      })}
    </svg>
  );
}

function MorningStockDemo() {
  const [stock, setStock] = useState([3, 18, 4, 22]);
  return (
    <div className={demoCard}>
      <ul className="space-y-4">
        {stock.map((qty, idx) => (
          <li key={PRODUCTS[idx][0]} className="flex items-center gap-3">
            <span className="text-3xl" aria-hidden="true">
              {PRODUCTS[idx][2]}
            </span>
            <div className="flex-1">
              <div className="flex justify-between font-bold">
                <span>{PRODUCTS[idx][0]}</span>
                <span>{qty} left</span>
              </div>
              <div className="mt-1 h-2.5 rounded-full bg-slate-100">
                <div
                  className={`h-2.5 rounded-full transition-[width,background-color] duration-200 ${
                    qty < 8 ? "bg-[#FF5C8A]" : "bg-[#2EC4A6]"
                  }`}
                  style={{ width: `${Math.min(100, qty * 4)}%` }}
                />
              </div>
            </div>
            <button
              type="button"
              onClick={() => setStock(stock.map((v, i) => (i === idx ? v + 10 : v)))}
              className={`rounded-full bg-[#24123A] px-3 py-1 text-sm font-bold text-white hover:bg-[#3A2159] ${focusRing}`}
              aria-label={`Add 10 ${PRODUCTS[idx][0]}`}
            >
              +10
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function NoonBillingDemo() {
  const [cart, setCart] = useState<Record<number, number>>({ 0: 1, 3: 2 });
  const lines = Object.entries(cart)
    .filter(([, qty]) => qty > 0)
    .map(([idx, qty]) => ({
      idx: Number(idx),
      item: PRODUCTS[Number(idx)],
      qty,
    }));
  const total = lines.reduce((sum, line) => sum + line.item[1] * line.qty, 0);

  const decrementLine = (idx: number) => {
    setCart((prev) => {
      const next = (prev[idx] || 0) - 1;
      if (next <= 0) {
        const copy = { ...prev };
        delete copy[idx];
        return copy;
      }
      return { ...prev, [idx]: next };
    });
  };

  const removeLine = (idx: number) => {
    setCart((prev) => {
      const copy = { ...prev };
      delete copy[idx];
      return copy;
    });
  };

  return (
    <div className={demoCard}>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {PRODUCTS.map(([name, price, emoji], idx) => (
          <button
            type="button"
            key={name}
            onClick={() => setCart({ ...cart, [idx]: (cart[idx] || 0) + 1 })}
            className={`rounded-2xl bg-[#FFF4E0] p-2 text-sm font-bold transition hover:bg-[#FFD76A] ${focusRing}`}
          >
            <span className="block text-3xl" aria-hidden="true">
              {emoji}
            </span>
            {name}
            <span className="block font-normal">{formatINR(price)}</span>
          </button>
        ))}
      </div>
      <div className="mt-4 border-t-2 border-dashed border-slate-300 pt-3" aria-live="polite">
        {lines.length === 0 && <p>Tap a product to start a bill.</p>}
        <div className="space-y-1.5">
          {lines.map((line) => (
            <div key={line.item[0]} className="flex items-center justify-between gap-2 text-base">
              <span className="min-w-0 truncate">
                {line.item[0]} × {line.qty}
              </span>
              <div className="flex shrink-0 items-center gap-2">
                <span className="font-semibold tabular-nums">
                  {formatINR(line.item[1] * line.qty)}
                </span>
                <button
                  type="button"
                  onClick={() => decrementLine(line.idx)}
                  aria-label={`Decrease ${line.item[0]} quantity`}
                  className={`flex h-6 w-6 items-center justify-center rounded-full bg-slate-100 text-xs font-bold hover:bg-[#FFD76A] ${focusRing}`}
                >
                  -
                </button>
                <button
                  type="button"
                  onClick={() => removeLine(line.idx)}
                  aria-label={`Remove ${line.item[0]} from bill`}
                  className={`flex h-6 w-6 items-center justify-center rounded-full bg-[#FF5C8A]/15 text-xs font-bold text-[#9F1239] hover:bg-[#FF5C8A]/25 ${focusRing}`}
                >
                  ×
                </button>
              </div>
            </div>
          ))}
        </div>
        <div className={`${displayFont} mt-3 flex items-center justify-between text-2xl font-extrabold`}>
          <span>Total</span>
          <span>{formatINR(total)}</span>
        </div>
        <button
          type="button"
          onClick={() => setCart({})}
          className={`mt-2 text-sm underline ${focusRing}`}
        >
          Clear bill
        </button>
      </div>
    </div>
  );
}

function EveningSalesDemo() {
  const week: [string, number][] = [
    ["Mon", 18],
    ["Tue", 22],
    ["Wed", 16],
    ["Thu", 27],
    ["Fri", 21],
    ["Sat", 31],
    ["Sun", 25],
  ];
  const [selected, setSelected] = useState(6);

  return (
    <div className={demoCard}>
      <p>Sales on {week[selected][0]}</p>
      <p className={`${displayFont} text-4xl font-extrabold`}>
        {formatINR(week[selected][1] * 1000)}
      </p>
      <div className="mt-5 flex h-44 items-end gap-2">
        {week.map(([day, val], idx) => (
          <button
            type="button"
            key={day}
            onClick={() => setSelected(idx)}
            aria-pressed={idx === selected}
            className={`flex h-full flex-1 flex-col justify-end text-sm ${focusRing}`}
          >
            <span
              className={`w-full rounded-t-xl transition-colors duration-150 ${
                idx === selected ? "bg-[#FF5C8A]" : "bg-[#6C5CE7]/40"
              }`}
              style={{ height: `${val * 3}%` }}
            />
            <span className="mt-1">{day}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function NightAssistantDemo() {
  const prompts: [string, string][] = [
    [
      "What should I order?",
      "Atta and oil are low. I drafted a Purchase Order (₹3,836) for Gopal Traders waiting for your approval.",
    ],
    [
      "How was today?",
      "Sales were ₹25,000 and expenses ₹8,000. ₹4,500 is still to be paid to you.",
    ],
    [
      "Who has not paid?",
      "Sharma Stores owes ₹3,200 and Anita Das owes ₹1,300.",
    ],
  ];
  const [active, setActive] = useState(0);
  const [poApproved, setPoApproved] = useState(false);

  return (
    <div className={demoCard}>
      <div className="min-h-[210px]" aria-live="polite">
        <p className="ml-auto w-fit rounded-3xl rounded-br-md bg-[#6C5CE7] px-4 py-2 text-white">
          {prompts[active][0]}
        </p>
        <div className="mt-3 w-fit max-w-[92%] rounded-3xl rounded-bl-md bg-[#FFF4E0] px-4 py-3">
          <p>{prompts[active][1]}</p>
          {active === 0 && (
            <div className="mt-3">
              {poApproved ? (
                <p className="inline-flex items-center gap-1.5 rounded-full bg-[#2EC4A6]/20 px-3.5 py-1.5 text-sm font-bold text-[#147A65]">
                  ✓ Approved — PO #PO-2026-041 queued for Gopal Traders
                </p>
              ) : (
                <button
                  type="button"
                  onClick={() => setPoApproved(true)}
                  className={`rounded-full bg-[#2EC4A6] px-4 py-2 text-sm font-extrabold text-[#24123A] shadow-sm transition hover:bg-[#26B094] ${focusRing}`}
                >
                  Approve Purchase Order
                </button>
              )}
            </div>
          )}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {prompts.map(([question], idx) => (
          <button
            type="button"
            key={question}
            onClick={() => setActive(idx)}
            aria-pressed={idx === active}
            className={`rounded-full border-2 border-[#24123A] px-3 py-1 text-sm font-bold transition ${
              idx === active ? "bg-[#FFD76A]" : "hover:bg-[#FFF4E0]"
            } ${focusRing}`}
          >
            {question}
          </button>
        ))}
      </div>
    </div>
  );
}

const SECTIONS = [
  {
    id: "morning",
    time: "8 in the morning",
    title: "Check the shelves",
    text: "See what is running low before the first customer walks in. Try adding stock.",
    bg: "bg-[#FFD9A8]",
    demo: <MorningStockDemo />,
  },
  {
    id: "noon",
    time: "1 in the afternoon",
    title: "Bill in a few taps",
    text: "Pick the products and the total adds itself up. Go ahead, make a bill.",
    bg: "bg-[#9FE3F0]",
    demo: <NoonBillingDemo />,
  },
  {
    id: "evening",
    time: "7 in the evening",
    title: "Count the day's money",
    text: "Compare today with the rest of the week. Tap any day.",
    bg: "bg-[#FF9E80]",
    demo: <EveningSalesDemo />,
  },
  {
    id: "night",
    time: "10 at night",
    title: "Ask before you sleep",
    text: "Ask in plain words. Orders, messages and refunds wait for your OK.",
    bg: "bg-[#24123A] text-white",
    demo: <NightAssistantDemo />,
  },
];

type TrustModalTopic = "privacy" | "terms" | "support" | null;

const TRUST_CONTENT: Record<
  Exclude<TrustModalTopic, null>,
  { title: string; body: string }
> = {
  privacy: {
    title: "Privacy Policy",
    body: "Each business workspace on EasyBiz AI is strictly isolated by X-Business-ID tenant boundaries. Passwords are hashed with Argon2id, sensitive tokens/API keys are redacted from logs, and store data is never shared across tenants.",
  },
  terms: {
    title: "Terms of Service",
    body: "EasyBiz AI assists retail & grocery SMBs with POS billing, GST splits, and double-entry bookkeeping drafts. Human-in-the-loop approvals ensure all supplier Purchase Orders and customer messages require explicit Owner or Manager authorization.",
  },
  support: {
    title: "Support",
    body: "Need help setting up GSTIN, supplier pricing links, or team roles? Reach our India onboarding desk at support@easybiz.in or open the Live Demo Store on the login page to explore sample workflows.",
  },
};

export default function LandingPage() {
  const [trustModal, setTrustModal] = useState<TrustModalTopic>(null);

  useEffect(() => {
    warmupBackendHealth();
  }, []);

  return (
    <div className="min-h-screen overflow-x-clip bg-[#24123A] font-['Plus_Jakarta_Sans',sans-serif] text-lg text-[#24123A]">
      <style>{`
        html { scroll-behavior: smooth; }
        @media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }
        .landing-cv-section { content-visibility: auto; contain-intrinsic-size: auto 540px; }
      `}</style>

      {/* Sunrise Hero */}
      <div className="bg-gradient-to-b from-[#6C5CE7] via-[#FF7A9C] to-[#FFD9A8]">
        <header className={`${container} flex items-center justify-between gap-2 py-4 text-white sm:py-5`}>
          <span className={`${displayFont} text-xl font-extrabold sm:text-2xl`}>EasyBiz AI</span>
          <div className="flex items-center gap-3 text-sm font-bold sm:gap-4 sm:text-base">
            <Link to={LOGIN_URL} className={`hover:underline ${focusRing}`}>
              Log in
            </Link>
            <Link to={SIGNUP_URL} className={`${pillBtn} bg-white !px-4 !py-2 text-[#24123A] sm:!px-5`}>
              Sign up
            </Link>
          </div>
        </header>

        <section className={`${container} pt-8 text-center text-white sm:pt-16`}>
          <div
            className="mx-auto h-20 w-20 rounded-full bg-[#FFD76A] ring-8 ring-[#FFD76A]/35 sm:h-24 sm:w-24"
            aria-hidden="true"
          />
          <h1
            className={`${displayFont} mt-6 text-4xl font-extrabold leading-[1.08] text-[#24123A] sm:mt-8 sm:text-6xl lg:text-8xl`}
          >
            From shutter up to shutter down.
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base text-[#24123A] sm:mt-6 sm:text-xl">
            EasyBiz AI helps you run your shop all day: stock, billing, money and an assistant
            that answers your questions.
          </p>
          <div className="mt-7 flex flex-col justify-center gap-3 sm:mt-8 sm:flex-row">
            <Link to={SIGNUP_URL} className={`${pillBtn} bg-[#24123A] text-white`}>
              Create your account
            </Link>
            <a href="#morning" className={`${pillBtn} bg-white text-[#24123A]`}>
              Spend a day with it
            </a>
          </div>
        </section>

        <div className="mt-10">
          <ShopSkyline />
        </div>
      </div>

      {/* Sticky Time-of-Day Nav */}
      <nav className="sticky top-0 z-20 bg-[#24123A] text-white" aria-label="Times of day">
        <div
          className={`${container} flex items-center justify-between gap-1 overflow-x-auto py-2 text-xs font-bold sm:justify-center sm:gap-6 sm:text-base`}
        >
          {[
            ["morning", "☀️ Morning"],
            ["noon", "🧾 Noon"],
            ["evening", "🌇 Evening"],
            ["night", "🌙 Night"],
          ].map(([id, label]) => (
            <a
              key={id}
              href={`#${id}`}
              className={`whitespace-nowrap rounded-full px-2 py-1 hover:bg-white/15 sm:px-4 ${focusRing}`}
            >
              {label}
            </a>
          ))}
        </div>
      </nav>

      {/* Morning -> Noon -> Evening -> Night Sections */}
      {SECTIONS.map((sec, index) => (
        <section key={sec.id} id={sec.id} className={`landing-cv-section scroll-mt-12 ${sec.bg}`}>
          <div className={`${container} grid items-center gap-8 py-14 sm:gap-10 sm:py-20 lg:grid-cols-2 lg:gap-20`}>
            <div className={index % 2 ? "lg:order-2" : ""}>
              <p className={`${displayFont} text-lg font-bold sm:text-2xl`}>{sec.time}</p>
              <h2 className={`${displayFont} mt-2 text-3xl font-extrabold leading-tight sm:mt-3 sm:text-5xl lg:text-6xl`}>
                {sec.title}
              </h2>
              <p className="mt-3 max-w-md text-base sm:mt-4 sm:text-lg">{sec.text}</p>
            </div>
            <div>
              {sec.demo}
              <p className="mt-3 text-center text-sm opacity-80">Sample data for illustration.</p>
            </div>
          </div>
        </section>
      ))}

      {/* Closing CTA */}
      <section className="bg-[#FFD76A] text-center">
        <div className={`${container} py-14 sm:py-20`}>
          <h2 className={`${displayFont} text-3xl font-extrabold sm:text-5xl lg:text-6xl`}>
            Tomorrow can start easier.
          </h2>
          <Link to={SIGNUP_URL} className={`${pillBtn} mt-8 bg-[#24123A] text-white`}>
            Create your account
          </Link>
        </div>
      </section>

      <footer className="py-8 text-center text-white">
        <div className={`${container} flex flex-col items-center justify-between gap-4 text-sm sm:flex-row`}>
          <p>© {new Date().getFullYear()} EasyBiz AI. Made in India for small businesses.</p>
          <div className="flex items-center gap-6 font-bold">
            <button
              type="button"
              onClick={() => setTrustModal("privacy")}
              className={`hover:underline ${focusRing}`}
            >
              Privacy Policy
            </button>
            <button
              type="button"
              onClick={() => setTrustModal("terms")}
              className={`hover:underline ${focusRing}`}
            >
              Terms of Service
            </button>
            <button
              type="button"
              onClick={() => setTrustModal("support")}
              className={`hover:underline ${focusRing}`}
            >
              Support
            </button>
          </div>
        </div>
      </footer>

      {trustModal && (
        <ModalPortal>
          <div
            className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4"
            role="dialog"
            aria-modal="true"
            aria-labelledby="trust-modal-title"
          >
            <div className="relative z-[101] max-h-[90vh] w-full max-w-md overflow-y-auto rounded-3xl bg-white p-6 text-[#24123A] shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 id="trust-modal-title" className={`${displayFont} text-2xl font-extrabold`}>
                {TRUST_CONTENT[trustModal].title}
              </h3>
              <button
                type="button"
                onClick={() => setTrustModal(null)}
                aria-label="Close modal"
                className={`rounded-full px-3 py-1 text-lg font-bold hover:bg-[#FFF4E0] ${focusRing}`}
              >
                ×
              </button>
            </div>
            <p className="mt-3 text-base leading-relaxed text-slate-700">
              {TRUST_CONTENT[trustModal].body}
            </p>
            <button
              type="button"
              onClick={() => setTrustModal(null)}
              className={`${pillBtn} mt-6 w-full bg-[#24123A] py-2.5 text-sm text-white`}
            >
              Close
            </button>
          </div>
        </div>
        </ModalPortal>
      )}
    </div>
  );
}
