package io.meshctx.phone;

import android.app.*;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.*;
import org.json.JSONObject;

/** Explicit user-controlled text messaging session. Never launches an app on receipt. */
public final class MessageService extends Service {
    static final String STOP="io.meshctx.phone.STOP";
    static final String LINK="meshctx.link", INBOX="meshctx.inbox";
    static final int ACTIVE=21, ALERT=22;
    private PhoneSync sync;
    private JSONObject words;
    private NotificationManager manager;

    private String t(String key){return words.optString(key,key);}
    private PendingIntent open(){
        return PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class),
                PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    private Notification.Builder notice(String channel,String key){
        return new Notification.Builder(this,channel)
            .setSmallIcon(R.drawable.status_icon)
            .setContentTitle("MeshCtx")
            .setContentText(t(key))
            .setVisibility(Notification.VISIBILITY_SECRET)
            .setContentIntent(open())
            .setLocalOnly(true);
    }
    @Override public int onStartCommand(Intent intent,int flags,int startId){
        if(intent==null || STOP.equals(intent.getAction())){finishLink();return START_NOT_STICKY;}
        try{
            sync=PhoneSync.get(this);
            if(sync.session==null){stopSelf();return START_NOT_STICKY;}
            words=new Link(this).words;
            manager=getSystemService(NotificationManager.class);
            manager.createNotificationChannel(new NotificationChannel(LINK,t("background"),NotificationManager.IMPORTANCE_LOW));
            manager.createNotificationChannel(new NotificationChannel(INBOX,t("newMail"),NotificationManager.IMPORTANCE_DEFAULT));
            PendingIntent halt=PendingIntent.getService(this,1,new Intent(this,MessageService.class)
                            .setAction(STOP),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
            Notification.Builder builder=notice(LINK,"background").setOngoing(true)
                    .addAction(new Notification.Action.Builder(null,t("halt"),halt).build());
            if(Build.VERSION.SDK_INT>=31)builder.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
            if(Build.VERSION.SDK_INT>=34)startForeground(ACTIVE,builder.build(),
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING);
            else startForeground(ACTIVE,builder.build());
            sync.start(this);
        }catch(Exception e){
            android.widget.Toast.makeText(this,words==null?"MeshCtx":t("error"),android.widget.Toast.LENGTH_SHORT).show();
            finishLink();
        }
        return START_NOT_STICKY;
    }
    void alert(String key){
        if(manager==null || !manager.areNotificationsEnabled())return;
        try{
            manager.notify(ALERT,notice(INBOX,key).setCategory(Notification.CATEGORY_MESSAGE)
                    .setAutoCancel(true).build());
        }catch(SecurityException ignored){/* notification permission changed */}
    }
    void clearAlert(){if(manager!=null)manager.cancel(ALERT);}
    void finishLink(){
        if(sync!=null)sync.stop(this);
        clearAlert();
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }
    @Override public void onDestroy(){
        if(sync!=null)sync.stop(this);
        clearAlert();
        super.onDestroy();
    }
    @Override public IBinder onBind(Intent intent){return null;}
}
