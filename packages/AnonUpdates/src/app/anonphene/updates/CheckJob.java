package app.anonphene.updates;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.SystemProperties;
import android.provider.Settings;

import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.TimeUnit;

/**
 * About once a day, at no set time, asks GitHub which AnonpheneOS release is newest, and shows a
 * notification once for each release newer than this phone's. Like FerroOS's update box:
 *
 * - It only reads where /releases/latest redirects to (the tag); nothing is downloaded.
 * - It sends no device details: a fixed user agent, no cookies.
 * - Settings → AnonpheneOS privacy → Check for updates turns it off (Settings.Global
 *   anon_update_checks = 0); it looks at that each time.
 *
 * Releases are tagged release-YYYYMMDDHH, and a build's own is ro.anonphene.release (build.sh).
 */
public class CheckJob extends JobService {
    static final String SETTING = "anon_update_checks";
    private static final int JOB = 1;
    private static final String REPO = "https://github.com/anti-ghostsec/AnonpheneOS";
    private static final String PREFIX = "release-";

    static void schedule(Context c) {
        JobScheduler js = c.getSystemService(JobScheduler.class);
        if (js.getPendingJob(JOB) != null) return;
        js.schedule(new JobInfo.Builder(JOB, new ComponentName(c, CheckJob.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(TimeUnit.HOURS.toMillis(24), TimeUnit.HOURS.toMillis(12))
                .setPersisted(true)
                .build());
    }

    @Override
    public boolean onStartJob(JobParameters p) {
        if (Settings.Global.getInt(getContentResolver(), SETTING, 1) == 0) return false;
        new Thread(() -> {
            try {
                check();
            } catch (Exception ignored) {
                // Offline or GitHub out of reach: nothing to show; the next round tries again.
            }
            jobFinished(p, false);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters p) {
        return false;
    }

    private void check() throws Exception {
        long mine = number(SystemProperties.get("ro.anonphene.release", ""));
        if (mine <= 0) return;
        HttpURLConnection c = (HttpURLConnection) new URL(REPO + "/releases/latest").openConnection();
        c.setInstanceFollowRedirects(false);
        c.setRequestMethod("HEAD");
        c.setUseCaches(false);
        c.setConnectTimeout(20000);
        c.setReadTimeout(20000);
        c.setRequestProperty("User-Agent", "AnonpheneOS-updates");
        String tag;
        try {
            String loc = c.getHeaderField("Location");
            int at = loc == null ? -1 : loc.indexOf("/releases/tag/");
            if (at < 0) return;
            tag = loc.substring(at + "/releases/tag/".length());
        } finally {
            c.disconnect();
        }
        if (number(tag.startsWith(PREFIX) ? tag.substring(PREFIX.length()) : "") <= mine) return;
        SharedPreferences prefs = createDeviceProtectedStorageContext()
                .getSharedPreferences("updates", MODE_PRIVATE);
        if (tag.equals(prefs.getString("shown", null))) return;
        notify(tag);
        prefs.edit().putString("shown", tag).apply();
    }

    /** A release number (YYYYMMDDHH), or -1 if it isn't one. */
    static long number(String s) {
        if (s == null || s.length() != 10) return -1;
        for (int i = 0; i < s.length(); i++) if (!Character.isDigit(s.charAt(i))) return -1;
        return Long.parseLong(s);
    }

    private void notify(String tag) {
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("updates", getString(R.string.channel),
                NotificationManager.IMPORTANCE_DEFAULT));
        Intent open = new Intent(Intent.ACTION_VIEW, Uri.parse(REPO + "/releases/tag/" + tag))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        nm.notify(1, new Notification.Builder(this, "updates")
                .setSmallIcon(R.drawable.ic_update)
                .setContentTitle(getString(R.string.title))
                .setContentText(getString(R.string.text, tag.substring(PREFIX.length())))
                .setContentIntent(PendingIntent.getActivity(this, 0, open, PendingIntent.FLAG_IMMUTABLE))
                .setAutoCancel(true)
                .build());
    }
}
