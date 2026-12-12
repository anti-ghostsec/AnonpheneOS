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

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

/**
 * About once a day, at no set time, reads AnonpheneOS's list of the newest release for each kind
 * of phone, and shows a notification once for each release newer than this phone's.
 *
 * - The list is one small text file in the repository (releases/latest.txt), the same for every
 *   phone: nothing in the request says which phone asks. Nothing else is downloaded.
 * - It sends no device details: a fixed user agent, no cookies.
 * - Settings → AnonpheneOS privacy → Check for updates turns it off (Settings.Global
 *   anon_update_checks = 0); it looks at that each time.
 *
 * Releases are tagged release-YYYYMMDDHH, and a build's own is ro.anonphene.release (build.sh).
 * Each line of the list is "<device> <tag>", the device being the build's
 * ro.product.system.device (generic_arm64 for the GSI, the codename for a phone's own build).
 */
public class CheckJob extends JobService {
    static final String SETTING = "anon_update_checks";
    private static final int JOB = 1;
    private static final String REPO = "https://github.com/anti-ghostsec/AnonpheneOS";
    private static final String LIST =
            "https://raw.githubusercontent.com/anti-ghostsec/AnonpheneOS/main/releases/latest.txt";
    private static final String PREFIX = "release-";
    private static final int MAX_LIST = 64 * 1024;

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
        String device = SystemProperties.get("ro.product.system.device", "");
        if (mine <= 0 || device.isEmpty()) return;
        String tag = newest(fetchList(), device);
        if (tag == null || number(tag.substring(PREFIX.length())) <= mine) return;
        SharedPreferences prefs = createDeviceProtectedStorageContext()
                .getSharedPreferences("updates", MODE_PRIVATE);
        if (tag.equals(prefs.getString("shown", null))) return;
        notify(tag);
        prefs.edit().putString("shown", tag).apply();
    }

    private static String fetchList() throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(LIST).openConnection();
        c.setInstanceFollowRedirects(false);
        c.setUseCaches(false);
        c.setConnectTimeout(20000);
        c.setReadTimeout(20000);
        c.setRequestProperty("User-Agent", "AnonpheneOS-updates");
        try {
            if (c.getResponseCode() != 200) return "";
            StringBuilder out = new StringBuilder();
            try (BufferedReader r = new BufferedReader(
                    new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8))) {
                char[] buf = new char[4096];
                int n;
                while ((n = r.read(buf)) > 0 && out.length() < MAX_LIST) out.append(buf, 0, n);
            }
            return out.toString();
        } finally {
            c.disconnect();
        }
    }

    /** This device's newest release tag in the list, or null if the list has none for it. */
    static String newest(String list, String device) {
        String best = null;
        for (String line : list.split("\n")) {
            String[] f = line.trim().split("\\s+");
            if (f.length != 2 || f[0].startsWith("#") || !f[0].equals(device)) continue;
            if (!f[1].startsWith(PREFIX) || number(f[1].substring(PREFIX.length())) <= 0) continue;
            if (best == null || number(f[1].substring(PREFIX.length()))
                    > number(best.substring(PREFIX.length()))) best = f[1];
        }
        return best;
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
