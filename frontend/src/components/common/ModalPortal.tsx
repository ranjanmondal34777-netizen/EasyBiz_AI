import type { ReactNode } from "react";
import { createPortal } from "react-dom";

interface ModalPortalProps {
  children: ReactNode;
}

/**
 * Renders modals and drawers directly into document.body so they sit cleanly
 * above sticky headers, sidebars, and parent layout/spacing containers.
 */
export function ModalPortal({ children }: ModalPortalProps) {
  if (typeof document === "undefined") {
    return null;
  }
  return createPortal(children, document.body);
}
