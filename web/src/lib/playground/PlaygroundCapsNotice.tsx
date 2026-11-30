import { MessageCard } from "@opal/components";
import { markdown } from "@opal/utils";
import { useTranslations } from "next-intl";
import { CONTACT_SALES_URL } from "@/lib/constants";
import { ValidSources } from "@/lib/connectors/types/source";
import { capReached, type PlaygroundCaps } from "@/lib/playground/caps";

export interface PlaygroundCapsNoticeProps {
  caps: PlaygroundCaps;
  /** The source the page adds; the caps of that source alone join the notice. */
  source?: ValidSources;
}

/** The playground's data caps, with what is used, on the admin pages where an
 * admin adds things. Renders nothing off the playground, where `caps` is
 * empty. */
export default function PlaygroundCapsNotice({
  caps,
  source,
}: PlaygroundCapsNoticeProps) {
  const t = useTranslations("common.playground.caps");
  const connectors = caps.connectors;
  if (!connectors) return null;
  const args = {
    used: connectors.used,
    limit: connectors.limit,
    salesUrl: CONTACT_SALES_URL,
  };
  const reached = capReached(connectors);
  const lines = [
    reached ? t("connectorsReached", args) : t("connectors", args),
  ];
  if (source === ValidSources.Web && caps.crawl_pages != null) {
    lines.push(t("crawlPages", { limit: caps.crawl_pages }));
  }
  return (
    <MessageCard
      variant={reached ? "warning" : "info"}
      title={t("title")}
      description={markdown(lines.join("\n\n"))}
    />
  );
}
