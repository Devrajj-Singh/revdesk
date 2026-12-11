import { ShieldAlert } from "lucide-react";
import Link from "next/link";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function ForbiddenPage() {
  return (
    <div className="mx-auto max-w-md">
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2 text-red-700">
            <ShieldAlert className="size-4" aria-hidden="true" />
            <CardTitle>Access denied</CardTitle>
          </div>
          <CardDescription>
            You do not have an active workspace membership or role permission for this resource.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex gap-3 text-xs">
          <Link
            href="/workspaces"
            className="inline-flex h-8 items-center rounded-lg bg-primary px-3 font-medium text-primary-foreground"
          >
            View my workspaces
          </Link>
          <Link
            href="/"
            className="inline-flex h-8 items-center rounded-lg border border-border px-3 font-medium"
          >
            System status
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
