package io.meshctx.phone;

import android.app.Activity;
import android.content.Intent;
import android.graphics.*;
import android.hardware.Camera;
import android.os.Bundle;
import android.view.*;
import com.google.zxing.*;
import com.google.zxing.qrcode.QRCodeReader;
import java.io.InputStream;
import java.util.EnumMap;

// Camera frames and user-selected QR images are decoded locally. No storage access.
@SuppressWarnings("deprecation")
public final class ScanActivity extends Activity implements SurfaceHolder.Callback, Camera.PreviewCallback {
    Camera camera;
    int frames;

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        SurfaceView view=new SurfaceView(this);
        view.getHolder().addCallback(this);
        setContentView(view);
    }
    @Override public void surfaceCreated(SurfaceHolder holder) {
        try {
            camera=Camera.open();
            Camera.Parameters params=camera.getParameters();
            if(params.getSupportedFocusModes().contains(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE)){
                params.setFocusMode(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE);
                camera.setParameters(params);
            }
            camera.setDisplayOrientation(90);
            camera.setPreviewDisplay(holder);
            camera.setPreviewCallback(this);
            camera.startPreview();
        } catch(Exception e){finish();}
    }
    @Override public void surfaceChanged(SurfaceHolder h,int format,int w,int height){}
    @Override public void surfaceDestroyed(SurfaceHolder h){release();}
    @Override public void onPause(){release();super.onPause();}
    private void release(){
        if(camera!=null){
            camera.setPreviewCallback(null);
            camera.stopPreview();
            camera.release();
            camera=null;
        }
    }
    static String scan(LuminanceSource image) throws Exception {
        EnumMap<DecodeHintType,Object> hints=new EnumMap<>(DecodeHintType.class);
        hints.put(DecodeHintType.TRY_HARDER,Boolean.TRUE);
        String text=new QRCodeReader().decode(new BinaryBitmap(
            new com.google.zxing.common.HybridBinarizer(image)),hints).getText();
        Link.parse(text);
        return text;
    }
    static String fromImage(Activity a, android.net.Uri uri) throws Exception {
        BitmapFactory.Options opt=new BitmapFactory.Options();
        opt.inJustDecodeBounds=true;
        try (InputStream in=a.getContentResolver().openInputStream(uri)) {
            BitmapFactory.decodeStream(in,null,opt);
        }
        if (opt.outWidth<1 || opt.outHeight<1) throw new java.io.IOException("image");
        opt.inSampleSize=1;
        while (Math.max(opt.outWidth,opt.outHeight)/opt.inSampleSize>1600) opt.inSampleSize*=2;
        opt.inJustDecodeBounds=false;
        try (InputStream in=a.getContentResolver().openInputStream(uri)){
            Bitmap b=BitmapFactory.decodeStream(in,null,opt);
            int w=b.getWidth(),h=b.getHeight();
            int[] pix=new int[w*h];
            b.getPixels(pix,0,w,0,0,w,h);b.recycle();
            return scan(new RGBLuminanceSource(w,h,pix));
        }
    }
    @Override public void onPreviewFrame(byte[] bytes,Camera cam) {
        if(camera==null || frames++%5!=0)return;
        try {
            Camera.Size s=cam.getParameters().getPreviewSize();
            String raw=scan(new PlanarYUVLuminanceSource(bytes,s.width,s.height,0,0,s.width,s.height,false));
            setResult(RESULT_OK,new Intent().putExtra("qr",raw));
            finish();
        } catch (Exception ignored) { /* wait for a readable frame */ }
    }
}
