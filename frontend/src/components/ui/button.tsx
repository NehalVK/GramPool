import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-[0.9375rem] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:ring-offset-2 disabled:opacity-45 disabled:pointer-events-none [&_svg]:pointer-events-none [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-primary-hover",
        secondary: "border border-primary bg-white text-primary hover:bg-primary-soft",
        outline: "border border-input bg-white text-foreground hover:bg-surface",
        ghost: "text-foreground hover:bg-surface",
        quiet: "text-primary hover:bg-primary-soft",
        danger: "text-destructive hover:bg-danger-soft",
        destructive: "bg-destructive text-destructive-foreground hover:bg-[#a93226]",
        accent: "board text-ink hover:brightness-95",
        link: "text-primary underline-offset-4 hover:underline",
        dark: "bg-ink text-white hover:bg-[#0d1830]",
      },
      size: {
        sm: "h-8 px-3 text-[0.8125rem]",
        default: "h-auto min-h-10 whitespace-normal px-4 py-1.5 text-center leading-snug",
        lg: "h-auto min-h-12 whitespace-normal px-5 py-2 text-center text-[1.0625rem] leading-snug",
        xl: "h-auto min-h-14 whitespace-normal px-6 py-2.5 text-center text-[1.0625rem] leading-snug",
        icon: "h-10 w-10",
        tap: "h-12 min-w-12 px-3 text-xl",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, size, asChild = false, ...props }, ref) => {
  const Comp = asChild ? Slot : "button";
  return <Comp className={cn(buttonVariants({ variant, size }), className)} ref={ref as any} {...props} />;
});
Button.displayName = "Button";
export { buttonVariants };
