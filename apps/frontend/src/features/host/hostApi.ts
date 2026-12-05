const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

export const TAG_FIELDS = ["genre", "mood", "energy", "theme"] as const;
export type TagField = (typeof TAG_FIELDS)[number];

export type HostChannel = Record<TagField, string[]> & {
  slug: string;
  title: string;
  description: string;
  coverImageUrl: string;
  visualLoopUrl: string | null;
  isPublished: boolean;
  muxOutdated: boolean;
  canEdit: boolean;
  streamLink: string;
  hostImageUrl: string | null;
  hostImageStyle: "waist" | "full" | "logo" | null;
};

export type HostView = {
  channel: HostChannel;
  options: Record<TagField, string[]>;
  defaultCover: string;
};

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}/api/host/channels/${path}`, { ...init, credentials: "include" });
  if (!res.ok) {
    if (res.status === 401) throw new Error("Sign in to manage this channel.");
    const detail = (await res.json().catch(() => null))?.detail;
    throw new Error(typeof detail === "string" ? detail : "Something went wrong. Try again.");
  }
  return res.json();
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

function file(f: File): RequestInit {
  const body = new FormData();
  body.append("file", f);
  return { method: "POST", body };
}

export const hostApi = (slug: string) => ({
  load: () => call<HostView>(slug),
  save: (patch: Partial<HostChannel>) => call<HostView>(slug, json("PATCH", patch)),
  uploadImage: (f: File) => call<{ url: string }>(`${slug}/upload/image`, file(f)),
  uploadHostImage: (f: File) => call<{ url: string }>(`${slug}/upload/host-image`, file(f)),
  uploadVideo: (f: File) => call<{ url: string }>(`${slug}/upload/video`, file(f)),
  frame: (videoUrl: string, seconds: number) =>
    call<{ url: string }>(`${slug}/upload/video-frame`, json("POST", { videoUrl, seconds })),
});
