package com.kuzmix.ai.notifications

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.kuzmix.ai.data.preferences.UserPreferences
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * The repeating alarm dies on reboot. This receiver re-arms it — but only
 * if the user still has Profile → Notifications switched on.
 */
class StudyReminderBootReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Intent.ACTION_BOOT_COMPLETED) return

        val pendingResult = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            try {
                val enabled = UserPreferences(context).notificationsEnabled.first()
                if (enabled) StudyReminder.schedule(context)
            } finally {
                withContext(Dispatchers.Main) { pendingResult.finish() }
            }
        }
    }
}
