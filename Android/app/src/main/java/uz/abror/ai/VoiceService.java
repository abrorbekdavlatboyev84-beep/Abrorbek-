package uz.abror.ai;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.media.*;
import android.os.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public class VoiceService extends Service {
    static final String START="uz.abror.ai.START", STOP="uz.abror.ai.STOP", SKIP="uz.abror.ai.SKIP";
    private static final int ID=701;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private final AtomicBoolean alive=new AtomicBoolean(false), skip=new AtomicBoolean(false);
    private volatile AudioRecord mic;
    private volatile MediaPlayer player;
    private Thread worker;
    private Client client;
    private PowerManager.WakeLock wake;
    private AudioManager audio;
    private int priorMode;
    private boolean routed, sco, audioModeSet;
    private final Runnable timeout=()->finishSession("30 daqiqalik sessiya tugadi. Qayta yoqishingiz mumkin.");
    @Override public IBinder onBind(Intent i){return null;}
    @Override public void onCreate(){
        super.onCreate();
        NotificationChannel channel=new NotificationChannel("conversation","Jonli suhbat",NotificationManager.IMPORTANCE_LOW);
        channel.setDescription("Faol mikrofon va suhbatni to‘xtatish");
        getSystemService(NotificationManager.class).createNotificationChannel(channel);
    }
    private Notification notification(String status){
        PendingIntent page=PendingIntent.getActivity(this,1,new Intent(this,MainActivity.class),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        PendingIntent stop=PendingIntent.getService(this,2,new Intent(this,VoiceService.class).setAction(STOP),PendingIntent.FLAG_IMMUTABLE);
        PendingIntent next=PendingIntent.getService(this,3,new Intent(this,VoiceService.class).setAction(SKIP),PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this,"conversation").setSmallIcon(R.drawable.ic_jarvis)
            .setContentTitle("ABROR AI · "+WakeCommand.name(Shared.role)).setContentText(status)
            .setCategory(Notification.CATEGORY_SERVICE).setVisibility(Notification.VISIBILITY_PUBLIC)
            .setOngoing(true).setOnlyAlertOnce(true).setContentIntent(page)
            .addAction(new Notification.Action.Builder(null,"Ovozni o‘tkazish",next).build())
            .addAction(new Notification.Action.Builder(null,"To‘xtatish",stop).build()).build();
    }
    @Override public int onStartCommand(Intent i,int flags,int startId){
        if(i==null){stopSelf();return START_NOT_STICKY;}
        String action=i.getAction();
        if(STOP.equals(action)){finishSession("Suhbat to‘xtatildi.");return START_NOT_STICKY;}
        if(SKIP.equals(action)){skip.set(true);return START_NOT_STICKY;}
        if(!START.equals(action)||alive.get()||Shared.running)return START_NOT_STICKY;
        client=Shared.client;
        if(client==null||client.token.isEmpty()||Shared.busy||!i.getBooleanExtra("consent",false)||
                checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){
            Shared.status="Avval juftlang va mikrofon ruxsatini bering.";stopSelf();return START_NOT_STICKY;
        }
        boolean wakeOnly=i.getBooleanExtra("wakeOnly",true);
        try{
            Notification n=notification("Mikrofon faollashmoqda");
            if(Build.VERSION.SDK_INT>=30)startForeground(ID,n,ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE|ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
            else startForeground(ID,n);
            alive.set(true);Shared.running=true;Shared.busy=false;
            wake=getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"AbrorAI:VoiceSession");
            wake.acquire(31*60*1000L);
            ui.postDelayed(timeout,30*60*1000L);
            worker=new Thread(()->runConversation(wakeOnly),"abror-voice");worker.start();
        }catch(Exception e){finishSession("Mikrofon xizmatini boshlash imkoni bo‘lmadi. Ilovani ochib qayta urinib ko‘ring.");}
        return START_NOT_STICKY;
    }
    private void state(String s,String publicStatus){
        if(!alive.get())return;
        Shared.status=s;
        try{getSystemService(NotificationManager.class).notify(ID,notification(publicStatus));}catch(Exception ignored){}
    }
    private void routeAudio(){
        audio=getSystemService(AudioManager.class);
        priorMode=audio.getMode();
        audio.setMode(AudioManager.MODE_IN_COMMUNICATION);audioModeSet=true;
        try{
            if(Build.VERSION.SDK_INT>=31){
                for(AudioDeviceInfo d:audio.getAvailableCommunicationDevices()){
                    if(d.getType()==AudioDeviceInfo.TYPE_BLUETOOTH_SCO||d.getType()==AudioDeviceInfo.TYPE_BLE_HEADSET){
                        routed=audio.setCommunicationDevice(d);if(routed)return;
                    }
                }
                for(AudioDeviceInfo d:audio.getAvailableCommunicationDevices()){
                    if(d.getType()==AudioDeviceInfo.TYPE_WIRED_HEADSET||d.getType()==AudioDeviceInfo.TYPE_USB_HEADSET){
                        routed=audio.setCommunicationDevice(d);if(routed)return;
                    }
                }
            }else if(audio.isBluetoothScoAvailableOffCall()){
                for(AudioDeviceInfo d:audio.getDevices(AudioManager.GET_DEVICES_INPUTS)){
                    if(d.getType()==AudioDeviceInfo.TYPE_BLUETOOTH_SCO){audio.startBluetoothSco();audio.setBluetoothScoOn(true);sco=true;Thread.sleep(1200);break;}
                }
            }
        }catch(Exception ignored){}
    }
    private byte[] listen()throws Exception{
        int size=AudioRecord.getMinBufferSize(16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT);
        if(size<=0)throw new IOException("Bu mikrofon 16 kHz PCM formatini ocholmadi.");
        AudioRecord rec=new AudioRecord(MediaRecorder.AudioSource.VOICE_COMMUNICATION,16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,Math.max(size,6400));
        if(rec.getState()!=AudioRecord.STATE_INITIALIZED){rec.release();rec=new AudioRecord(MediaRecorder.AudioSource.MIC,16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,Math.max(size,6400));}
        mic=rec;
        try{
            if(!alive.get())return null;
            if(rec.getState()!=AudioRecord.STATE_INITIALIZED)throw new IOException("Mikrofon ishga tushmadi.");
            rec.startRecording();
            if(rec.getRecordingState()!=AudioRecord.RECORDSTATE_RECORDING)throw new IOException("Mikrofon band yoki ruxsat yo‘q.");
            VoiceGate gate=new VoiceGate();
            short[] frame=new short[VoiceGate.FRAME];int used=0;
            while(alive.get()){
                int n=rec.read(frame,used,frame.length-used,AudioRecord.READ_BLOCKING);
                if(n<0){if(!alive.get())return null;throw new IOException("Mikrofondan ovoz olinmadi.");}
                if(n==0)continue;
                used+=n;
                if(used==frame.length){
                    byte[] wav=gate.feed(frame,used);used=0;
                    if(wav!=null)return wav;
                }
            }
            return null;
        } finally{
            mic=null;try{rec.stop();}catch(Exception ignored){}rec.release();
        }
    }
    private void runConversation(boolean wakeOnly){
        long until=0;
        try{
            routeAudio();
            while(alive.get()){
                Shared.busy=false;
                state(wakeOnly&&SystemClock.elapsedRealtime()>until?"“Salom, JARVIS” deb chaqiring.":"Tinglayapman…","Tinglayapman");
                byte[] wav=listen();
                if(!alive.get()||wav==null)break;
                Shared.busy=true;state("Ovoz tanilmoqda…","Ovoz tanilmoqda");
                String text=client.transcribe(wav);
                if(!alive.get())break;
                if(text.isEmpty())continue;
                Shared.transcript=text;
                if(WakeCommand.stop(text)){ui.post(()->finishSession("Ovozli buyruq bilan to‘xtatildi."));return;}
                WakeCommand called=WakeCommand.parse(text);
                if(called!=null){Shared.role=called.role;text=called.question;}
                else if(wakeOnly&&SystemClock.elapsedRealtime()>until){continue;}
                if(WakeCommand.stop(text)){ui.post(()->finishSession("Ovozli buyruq bilan to‘xtatildi."));return;}
                String role=Shared.role;
                String answer;
                Shared.reply="";
                if(called!=null&&text.isEmpty()){
                    answer=WakeCommand.greeting(role);Shared.reply=answer;
                }else{
                    state("Javob tayyorlanmoqda…","AI javob tayyorlamoqda");
                    answer=client.chat(text,role,true,t->{if(alive.get())Shared.reply=t;});
                }
                if(!alive.get())break;
                skip.set(false);
                state("Madina javob bermoqda…","Ovozli javob");
                speak(answer,role);
                until=SystemClock.elapsedRealtime()+45000;
            }
        }catch(Exception e){
            if(alive.get()){
                if(e instanceof Client.AuthException)client.token="";
                String error=e instanceof Client.AuthException?"Juftlash muddati tugadi. Qayta juftlang.":"Ovozli suhbatda xato: "+(e.getMessage()==null?"mikrofon yoki aloqa":e.getMessage());
                ui.post(()->finishSession(error));
            }
        }finally{
            if(audio!=null&&audioModeSet){
                try{if(Build.VERSION.SDK_INT>=31&&routed)audio.clearCommunicationDevice();if(sco){audio.stopBluetoothSco();audio.setBluetoothScoOn(false);}audio.setMode(priorMode);}catch(Exception ignored){}
            }
            ui.post(()->{if(alive.get())finishSession("Suhbat yakunlandi.");Shared.running=false;Shared.busy=false;});
        }
    }
    private void speak(String answer,String role)throws Exception{
        List<String> parts=SpeechChunks.split(answer);
        ExecutorService tts=Executors.newSingleThreadExecutor();
        Future<byte[]> next=null;
        try{
            if(!parts.isEmpty())next=tts.submit(()->client.speech(parts.get(0),role));
            for(int n=0;n<parts.size()&&alive.get()&&!skip.get();n++){
                byte[] mp3=next.get(100,TimeUnit.SECONDS);
                if(!alive.get()||skip.get())break;
                if(n+1<parts.size()){final String piece=parts.get(n+1);next=tts.submit(()->client.speech(piece,role));}
                play(mp3);
            }
        }finally{
            if(next!=null&&!next.isDone()){client.abort();next.cancel(true);}
            tts.shutdownNow();
        }
    }
    private void play(byte[] mp3)throws Exception{
        File f=File.createTempFile("abr_voice_",".mp3",getCacheDir());
        MediaPlayer mp=new MediaPlayer();player=mp;
        CountDownLatch done=new CountDownLatch(1);
        try{
            try(FileOutputStream out=new FileOutputStream(f)){out.write(mp3);}
            mp.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build());
            mp.setDataSource(f.getAbsolutePath());
            mp.setOnCompletionListener(p->done.countDown());
            mp.setOnErrorListener((p,x,y)->{done.countDown();return true;});
            mp.prepare();if(!alive.get()||skip.get())return;mp.start();
            long end=SystemClock.elapsedRealtime()+150000;
            while(alive.get()&&!skip.get()&&SystemClock.elapsedRealtime()<end){if(done.await(150,TimeUnit.MILLISECONDS))break;}
        }finally{player=null;mp.release();f.delete();}
    }
    private void finishSession(String reason){
        boolean was=alive.getAndSet(false);
        Shared.status=reason;
        if(was){
            AudioRecord r=mic;if(r!=null)try{r.stop();}catch(Exception ignored){}
            if(client!=null){client.abort();new Thread(client::cancel,"abror-cancel").start();}
        }
        ui.removeCallbacks(timeout);stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();
    }
    @Override public void onDestroy(){
        if(alive.get())finishSession("Suhbat to‘xtatildi.");
        ui.removeCallbacks(timeout);
        if(wake!=null&&wake.isHeld())wake.release();
        if(worker==null||!worker.isAlive()){Shared.running=false;Shared.busy=false;}
        super.onDestroy();
    }
}
