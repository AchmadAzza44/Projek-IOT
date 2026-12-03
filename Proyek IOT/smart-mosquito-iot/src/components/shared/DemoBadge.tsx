import { FlaskConical } from 'lucide-react'
import { Badge } from '@/components/ui/badge'

interface DemoBadgeProps {
  label?: string
  className?: string
}

export function DemoBadge({ label = 'DEMO DATA', className }: DemoBadgeProps) {
  return (
    <Badge variant="warning" className={className}>
      <FlaskConical className="h-3 w-3" />
      <span>{label}</span>
    </Badge>
  )
}

