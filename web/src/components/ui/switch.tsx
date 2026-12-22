import type { ComponentProps } from 'react'
import { Switch as SwitchPrimitive } from 'radix-ui'
import { cn } from '@/lib/utils'

/** An on/off switch. The button is larger than the drawn track: 44px on touch screens, like every button. */
export function Switch({ className, ...props }: ComponentProps<typeof SwitchPrimitive.Root>) {
  return (
    <SwitchPrimitive.Root
      data-slot="switch"
      className={cn(
        'group inline-flex h-9 w-10 shrink-0 cursor-pointer items-center justify-center rounded-full pointer-coarse:size-11',
        className,
      )}
      {...props}
    >
      <span className="flex h-5.5 w-10 items-center rounded-full border border-input bg-muted px-0.5 transition-colors duration-120 group-data-[state=checked]:border-primary group-data-[state=checked]:bg-primary motion-reduce:transition-none">
        <SwitchPrimitive.Thumb className="block size-4 rounded-full bg-ink-2 transition-transform duration-120 data-[state=checked]:translate-x-4.5 data-[state=checked]:bg-primary-foreground motion-reduce:transition-none" />
      </span>
    </SwitchPrimitive.Root>
  )
}
