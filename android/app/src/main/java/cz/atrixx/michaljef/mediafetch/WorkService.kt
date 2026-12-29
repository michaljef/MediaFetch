package cz.atrixx.michaljef.mediafetch

import android.app.*
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.IBinder
import androidx.compose.runtime.snapshotFlow
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.conflate

/** Lives only while something is being downloaded or converted and ends itself right after. */
class WorkService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private var watching: kotlinx.coroutines.Job? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        getSystemService(NotificationManager::class.java)
            .createNotificationChannel(NotificationChannel("work", t("Downloads"), NotificationManager.IMPORTANCE_LOW))
        try {
            startForeground(1, notification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } catch (e: Exception) {  // the system refuses when its daily limit is used up
            stopSelf()
            return START_NOT_STICKY
        }
        if (intent?.action == "pause") Engine.pauseAll()
        if (watching == null) watching = scope.launch {
            snapshotFlow { Engine.jobs.toList() }.conflate().collect {
                if (!Engine.busy()) {
                    stopForeground(STOP_FOREGROUND_REMOVE)
                    stopSelf()
                } else getSystemService(NotificationManager::class.java).notify(1, notification())
                delay(1000)
            }
        }
        return START_NOT_STICKY
    }

    /** Swiping the application away ends the work too, it waits paused in the queue. */
    override fun onTaskRemoved(rootIntent: Intent?) = Engine.pauseAll()

    override fun onTimeout(startId: Int, fgsType: Int) {
        Engine.pauseAll()
        stopSelf()
    }

    override fun onDestroy() = scope.cancel()

    private fun notification(): Notification {
        val running = Engine.jobs.filter { it.state == State.RUNNING }
        val progress = running.mapNotNull { it.progress }.takeIf { it.isNotEmpty() }?.average()
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val pause = PendingIntent.getService(this, 1, Intent(this, WorkService::class.java).setAction("pause"), PendingIntent.FLAG_IMMUTABLE)
        return Notification.Builder(this, "work").setSmallIcon(R.drawable.ic_note).setOngoing(true).setOnlyAlertOnce(true).setContentIntent(open)
            .setContentTitle(running.firstOrNull()?.title ?: "MediaFetch").setContentText(running.firstOrNull()?.detail)
            .setProgress(100, ((progress ?: 0.0) * 100).toInt(), progress == null)
            .addAction(Notification.Action.Builder(null, t("Pause all"), pause).build()).build()
    }
}
