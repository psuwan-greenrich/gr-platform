import type { ChannelTarget } from '../config/routing.js';
import type { IncidentRecord, IncomingAlert } from '../types/alert.js';

export type NotificationKind = 'alert' | 'recovery';

export interface NotificationPayload {
  kind: NotificationKind;
  incident: IncidentRecord;
  alert: IncomingAlert;
}

export interface ChannelAdapter {
  readonly name: string;
  send(target: ChannelTarget, payload: NotificationPayload): Promise<void>;
}
