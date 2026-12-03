import type { Metadata } from "next";
import { AudioLines, Globe2, BellRing, Ear } from "lucide-react";
import { LandingNav } from "@/features/landing/components/Nav";
import { LandingFooter } from "@/features/landing/components/Footer";
import { ArtistSubmissionForm } from "@/features/artist-submissions/components/ArtistSubmissionForm";

export const metadata: Metadata = {
  title: "WavePalace — For Artists",
  description:
    "Submit your music to WavePalace channels that play on the web and in VRChat worlds. Every track is reviewed by a human.",
};

// Only claim what the product actually does today.
const BENEFITS = [
  {
    icon: Globe2,
    title: "Web and VRChat",
    body: "Channels play in any browser and have a link that works in VRChat world video players.",
  },
  {
    icon: AudioLines,
    title: "Your name on the track",
    body: "Your title and artist name show as now-playing on the channel and are written into its VRChat video.",
  },
  {
    icon: BellRing,
    title: "Followers hear about it",
    body: "Listeners who follow a channel and opted into new-track alerts are notified when music is added.",
  },
  {
    icon: Ear,
    title: "Heard by a person",
    body: "A music director listens to every submission before anything goes into a rotation.",
  },
];

const STEPS = [
  { title: "Upload", body: "Add up to 10 MP3s (50 MB each) with title, genre and mood." },
  { title: "Review", body: "We listen and decide whether each song fits a channel." },
  {
    title: "Placement",
    body: "Approved songs are added to a channel's rotation. If it's a fit, we reach out by email.",
  },
];

const CRITERIA = [
  { title: "Format fit", body: "It belongs on at least one channel's genre and mood." },
  { title: "Professional production", body: "Finished, release-ready work rather than demos or rough ideas." },
  { title: "Audio quality", body: "A clean master: no clipping, no heavy low-bitrate artefacts." },
  { title: "Accurate metadata", body: "The exact release title and artist name, spelled as you want them shown." },
  { title: "Verified rights", body: "You own or control both the master and the composition, samples included." },
];

const FAQ = [
  {
    q: "Does WavePalace pay royalties?",
    a: "No. WavePalace does not currently pay royalties or placement fees to submitting artists, and a placement is not a certified stream for any royalty or chart system. Submit only if the exposure is worth it to you on those terms.",
  },
  {
    q: "Can I submit unreleased music?",
    a: "Yes, as long as you control the rights. Remember that an approved song becomes publicly playable on a channel, so check any exclusivity or release-date commitments first.",
  },
  {
    q: "Will I hear back?",
    a: "We contact you by email only if your music is a fit. There is no automatic acceptance or rejection notice.",
  },
  {
    q: "Can I have a song removed?",
    a: "Yes. Send a request through the takedown form and we will review it.",
    link: { href: "/legal/takedown", label: "Open the takedown form" },
  },
  {
    q: "Are my Spotify or SoundCloud links played?",
    a: "No. Links are used for attribution and review context only. Channels play the MP3s you upload.",
  },
];

function Section({
  id,
  eyebrow,
  title,
  children,
}: {
  id?: string;
  eyebrow: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section
      id={id}
      className="scroll-mt-20 border-t py-16 sm:py-20"
      style={{ borderColor: "var(--wp-border)" }}
    >
      <div className="mx-auto max-w-6xl px-6">
        <p className="mb-4 text-xs font-medium uppercase tracking-[0.15em] text-wp-violet">
          {eyebrow}
        </p>
        <h2 className="mb-10 max-w-xl text-2xl font-light tracking-tight text-wp-white">{title}</h2>
        {children}
      </div>
    </section>
  );
}

export default function ArtistsPage() {
  return (
    <div style={{ backgroundColor: "var(--wp-black)", color: "var(--wp-white)" }}>
      <LandingNav />
      <main>
        <section className="px-6 pb-20 pt-20 text-center sm:pt-28">
          <p className="mb-6 text-xs font-medium uppercase tracking-[0.15em] text-wp-violet">
            For artists
          </p>
          <h1 className="mx-auto max-w-3xl text-4xl leading-tight tracking-tight sm:text-6xl">
            <span className="block font-light">Your song, in the room</span>
            <span className="block font-medium text-wp-violet">where people hang out.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-wp-muted sm:text-lg">
            Send your tracks to be considered for WavePalace channels — looping visual music players that
            play on the web and in VRChat worlds.
          </p>
          <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
            <a
              href="#submit"
              className="rounded-full bg-gradient-to-r from-wave-500 to-glow-magenta px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-wave-600/30 transition hover:brightness-110"
            >
              Submit your music
            </a>
            <a
              href="/"
              className="rounded-full border border-white/15 bg-white/5 px-6 py-3 text-sm font-semibold text-white/80 transition hover:bg-white/10"
            >
              Hear the channels →
            </a>
          </div>
        </section>

        <Section eyebrow="What you get" title="Placement in a channel people leave on.">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {BENEFITS.map(({ icon: Icon, title, body }) => (
              <div key={title} className="rounded-2xl border border-white/10 bg-wp-s1 p-6">
                <Icon className="mb-4 h-5 w-5 text-wp-violet" aria-hidden="true" />
                <h3 className="mb-2 text-sm font-semibold text-wp-white">{title}</h3>
                <p className="text-sm leading-relaxed text-wp-muted">{body}</p>
              </div>
            ))}
          </div>
        </Section>

        <Section eyebrow="How it works" title="Three steps, one human review.">
          <ol className="grid gap-8 sm:grid-cols-3">
            {STEPS.map((step, i) => (
              <li key={step.title}>
                <span className="text-3xl font-light text-wp-violet">{i + 1}</span>
                <h3 className="mt-3 text-sm font-semibold text-wp-white">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-wp-muted">{step.body}</p>
              </li>
            ))}
          </ol>
        </Section>

        <Section eyebrow="Review criteria" title="What the music director listens for.">
          <ul className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
            {CRITERIA.map((c) => (
              <li key={c.title}>
                <h3 className="text-sm font-semibold text-wp-white">{c.title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-wp-muted">{c.body}</p>
              </li>
            ))}
          </ul>
          <p className="mt-10 rounded-xl border border-wp-amber/30 bg-wp-amber/10 p-4 text-sm text-wp-white">
            Songs are not added automatically. Submitting does not guarantee placement.
          </p>
        </Section>

        <Section id="submit" eyebrow="Submit" title="Send us your tracks.">
          <div className="mx-auto max-w-3xl">
            <ArtistSubmissionForm />
          </div>
        </Section>

        <Section eyebrow="FAQ" title="Straight answers.">
          <div className="max-w-3xl divide-y divide-white/10">
            {FAQ.map((item) => (
              <details key={item.q} className="group py-4">
                <summary className="cursor-pointer text-sm font-medium text-wp-white">{item.q}</summary>
                <p className="mt-3 text-sm leading-relaxed text-wp-muted">
                  {item.a}
                  {item.link && (
                    <>
                      {" "}
                      <a href={item.link.href} className="text-wp-violet underline underline-offset-2">
                        {item.link.label}
                      </a>
                    </>
                  )}
                </p>
              </details>
            ))}
          </div>
          <p className="mt-10 text-sm text-wp-muted">
            Want to run a whole channel instead?{" "}
            <a href="/submit" className="text-wp-violet underline underline-offset-2">
              Propose a channel
            </a>
            .
          </p>
        </Section>
      </main>
      <LandingFooter />
    </div>
  );
}
