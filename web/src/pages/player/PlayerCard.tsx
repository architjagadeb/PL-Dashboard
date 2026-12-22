import { useEffect, useRef, useState } from 'react'
import { Check, Copy, Download } from 'lucide-react'
import type { PercentilesResponse, ProfileResponse } from '@/api/types'
import { Button } from '@/components/ui/button'
import { CARD_SIZE, cardData, cardFileName, cardText, drawCard } from '@/lib/card'

/** The player as one picture, to save or copy. It is drawn in this browser and sent nowhere. */
export function PlayerCard({ profile, percentiles }: { profile: ProfileResponse; percentiles?: PercentilesResponse }) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [status, setStatus] = useState<'idle' | 'copied' | 'failed'>('idle')
  const data = cardData(profile, percentiles)
  const text = cardText(data)

  useEffect(() => {
    let current = true
    const ctx = canvasRef.current?.getContext('2d')
    if (!ctx) return
    const styles = getComputedStyle(document.documentElement)
    const draw = () => { if (current) drawCard(ctx, data, (name) => styles.getPropertyValue(name).trim()) }
    draw()
    // Again once the fonts are in, or the first card would keep the fallback face.
    if (document.fonts) {
      Promise.all(['700 128px "Radio Canada Big Variable"', '400 38px "Radio Canada Variable"'].map((f) => document.fonts.load(f, text))).then(draw, () => {})
    }
    return () => { current = false }
    // `text` holds everything the card shows.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text])

  const toBlob = () => new Promise<Blob>((resolve, reject) =>
    canvasRef.current!.toBlob((b) => (b ? resolve(b) : reject(new Error('no image'))), 'image/png'))

  async function download() {
    try {
      const url = URL.createObjectURL(await toBlob())
      const a = document.createElement('a')
      a.href = url
      a.download = cardFileName(data.name)
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setStatus('idle')
    } catch {
      setStatus('failed')
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': toBlob() })])
      setStatus('copied')
    } catch {
      setStatus('failed')
    }
  }

  return (
    <section aria-labelledby="card-title">
      <h2 id="card-title" className="text-section">Player card</h2>
      <canvas
        ref={canvasRef}
        role="img"
        aria-label={text}
        width={CARD_SIZE.width}
        height={CARD_SIZE.height}
        className="mt-4 aspect-[4/5] w-full"
      />
      <div className="mt-4 flex flex-wrap items-center gap-2">
        <Button variant="outline" onClick={download}><Download aria-hidden />Download</Button>
        <Button variant="ghost" onClick={copy}>{status === 'copied' ? <Check aria-hidden /> : <Copy aria-hidden />}Copy image</Button>
        <p role="status" className="text-sm text-muted-foreground">
          {status === 'copied' && 'Copied.'}
          {status === 'failed' && 'That did not work in this browser. Try the other button.'}
        </p>
      </div>
    </section>
  )
}
