import { arxivConnector } from "./connectors/arxiv";
import { githubReleasesConnector, githubSearchConnector } from "./connectors/github";
import { hnConnector } from "./connectors/hn";
import { rssConnector } from "./connectors/rss";
import type { Connector, SourceType } from "./types";

const connectors: Record<SourceType, Connector> = {
  rss: rssConnector,
  arxiv: arxivConnector,
  hn: hnConnector,
  github_search: githubSearchConnector,
  github_releases: githubReleasesConnector,
};

export function getConnector(type: string): Connector {
  const c = connectors[type as SourceType];
  if (!c) throw new Error(`no connector registered for source type "${type}"`);
  return c;
}
