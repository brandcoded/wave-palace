export interface MetricTotals {
  plays_started: number;
  qualified_plays: number;
  unique_listeners: number;
  listener_minutes: number;
  aggregate_tuning_hours: number;
}

export interface MetricsReport {
  start: string;
  end: string;
  note: string;
  totals: MetricTotals;
  daily: (MetricTotals & { day: string })[];
  channels: (MetricTotals & { channel_slug: string; channel_title: string; host_name: string })[];
  artists: (MetricTotals & { artist: string })[];
  tracks: (MetricTotals & {
    channel_slug: string;
    track_url: string;
    track_title: string;
    artist: string;
    isrc: string;
    duration_seconds: number | null;
  })[];
}
