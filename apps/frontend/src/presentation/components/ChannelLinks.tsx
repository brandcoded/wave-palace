"use client";

import { CopyLinkButton } from "@/presentation/components/CopyLinkButton";

/** The two links staff and hosts share: the web page and the VRChat player link. */
export function ChannelLinks({ slug, published, vrchat }: { slug: string; published: boolean; vrchat?: string }) {
  if (!published && !vrchat) return null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      {published && (
        <CopyLinkButton url={`${typeof window === "undefined" ? "" : window.location.origin}/channels/${slug}`} label="Web link" />
      )}
      {vrchat && <CopyLinkButton url={vrchat} label="VRChat link" />}
    </div>
  );
}
