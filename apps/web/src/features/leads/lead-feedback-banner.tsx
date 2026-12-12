"use client";

import { X } from "lucide-react";
import { useEffect } from "react";

import { Button } from "@/components/ui/button";

export function LeadFeedbackBanner({
  message,
  onDismiss,
  autoHideMs = 5000,
}: {
  message: string | null;
  onDismiss: () => void;
  autoHideMs?: number;
}) {
  useEffect(() => {
    if (!message || autoHideMs <= 0) {
      return;
    }
    const timer = window.setTimeout(() => {
      onDismiss();
    }, autoHideMs);
    return () => window.clearTimeout(timer);
  }, [message, autoHideMs, onDismiss]);

  if (!message) {
    return null;
  }

  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center justify-between gap-3 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950"
    >
      <span>{message}</span>
      <Button
        type="button"
        variant="ghost"
        size="icon-xs"
        aria-label="Dismiss notification"
        onClick={onDismiss}
        className="text-emerald-900 hover:bg-emerald-100 hover:text-emerald-950"
      >
        <X className="size-3.5" aria-hidden="true" />
      </Button>
    </div>
  );
}
