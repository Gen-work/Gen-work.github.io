# Chrome volume is low on Windows even at 100%

[中文排障手册](https://genn.work/chrome-volume/zh.html) · [日本語の手順](https://genn.work/chrome-volume/ja.html) · [English guide](https://genn.work/chrome-volume/)

**Start read-only.** This guide covers a specific symptom. Websites across Chrome sound very quiet, while other apps or system sounds on the same output are normal. Rule out the web player, tab mute, extensions, output selection and the app slider first. If all apps are quiet, investigate the output device.

## Agent checklist

1. Wait until dictation and calls have ended. Play familiar audio quietly. Inspect, pause, resume and inspect again. Identify the session whose peak follows the tab. If several sessions could match, stop and isolate the source.
2. Record the session master, mute and channel vector. A plausible match has `master = 1.0`, `muted = false` and the same unexpected drop on every channel. If all channels read 1.0, this fix does not apply.
3. Verify the intended baseline with the user or a previous reading. Preserve any custom balance. Obtain permission before writing. **Lower the player volume first.** Reversing −18 dB multiplies signal amplitude by about eight.
4. Preview one session. Only if its channels originally were all 1.0, save the current gains and gradually restore that instance alone. Leave the device, mixer master, registry, other sessions and communication settings untouched.
5. Enumerate again and replay the same passage. Confirm the gains and the listening result. If playback is still quiet, investigate other causes. A changed instance needs a fresh diagnosis.

## Commands

Review [chrome_volume.py](chrome_volume.py) first. Save it in a writable folder. Use PowerShell and 64-bit Python 3.10+ on Windows. The script uses the standard library, requires no administrator rights and makes no network requests. If your Python installation has no `py` launcher, use `python` instead of `py -3`.

```powershell
py -3 chrome_volume.py
```

An empty list means no Chrome render session was found. The session token is local to that instance. A nonzero peak during the roughly one-second sample helps distinguish simultaneous sessions. The check reads meter values and does not record audio.

| Uniform channel gain | Approximate change |
| ---: | ---: |
| 1.000000 | 0 dB |
| 0.125893 | −18 dB |
| 0.015849 | −36 dB |
| 0.001995 | −54 dB |
| 0.000251 | −72 dB |

Replace `SESSION_ID` with the returned `id`. Preview only, no writes.

```powershell
py -3 chrome_volume.py --restore SESSION_ID
```

After the checks and consent above, this **writes** to that one session. It creates a local `chrome-before-*.json` file first.

```powershell
py -3 chrome_volume.py --restore SESSION_ID --confirm-unity
```

An active capture session, detected dictation helper, mismatched channels or unexpected volume change can stop the operation. A partial ramp may leave intermediate values. Read again before doing anything else. Avoid concurrent volume edits. The Windows API has no atomic compare-and-set here.

To undo a completed restore, substitute the exact backup filename. This **reapplies the quieter values** and requires the same active instance still at unity.

```powershell
py -3 chrome_volume.py --undo BACKUP.json
```

Keep backups and raw logs private. Share relative timings and channel values without endpoint IDs, usernames, transcripts or session tokens.

## Why the slider can be misleading

Windows multiplies the session master and individual channel gains. The latter can persist across restarts. In two observed Codex desktop dictation cycles, one Chrome session went from −18 to −36 and back to −18 dB. A second went from 0 to −18 and back to 0 dB on the same output. Neither cycle captured the original missed restore. A matching value cannot identify the writer.

Avoid sampling only at the instant of release. In a separate follow-up after repair, 46 dictation cycles (including one cancellation) produced 49 Chrome session-level drops. All returned to 1.0. The Windows channel-change notifications reached unity 419–525 ms after the app’s stop request (median 458 ms). This range is specific to one machine and includes active sessions with no measured playback signal. Wait a few seconds and verify the actual session again.

For a recurrence, compare channel readings before, during and after voice input. If a dictation helper such as `dictation-ducking.exe` exits, check that the session returns to its **own** baseline. Record a missing session separately from a failed readback.

- [Microsoft · IChannelAudioVolume](https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nn-audioclient-ichannelaudiovolume)
- [Microsoft · GetSessionInstanceIdentifier](https://learn.microsoft.com/en-us/windows/win32/api/audiopolicy/nf-audiopolicy-iaudiosessioncontrol2-getsessioninstanceidentifier)
- [Windows reports in openai/codex #60161](https://github.com/openai/codex/issues/60161) and [#71301](https://github.com/openai/codex/issues/71301)

## 快速判断 · 判断の目安

**中文**　音量混音器显示 100%，只有 Chrome 网页声音很小，先只读核对播放峰值和每个声道。所有声道已经是 1.0、左右声道不一致、原值不明或还在录音时，不要执行恢复。经用户确认后只处理异常实例，恢复前调低网页播放器音量，恢复后重新读取。

**日本語**　音量ミキサーが 100% でも Chrome の音だけが小さい場合は、再生に連動するセッションのピークと各チャンネルを読み取ります。全チャンネルが 1.0、左右差がある、元の値が不明、録音中のいずれかに当てはまる場合は変更しません。利用者の同意を得て、プレーヤーの音量を下げてから対象のセッションだけを戻し、再度確認します。

## Offline tests

Run `py -3 -B -m unittest -v` in this directory. The tests use simulated sessions and never touch Windows audio.
