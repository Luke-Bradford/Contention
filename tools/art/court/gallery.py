"""Publish the current model showcase and verified links to local battle studies."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import warnings
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageStat

HERE = Path(__file__).resolve().parent
SAVED = HERE.parents[2] / "Saved"
COURT = SAVED / "Court"
SITE = SAVED / "Art"


def valid(path, size=None):
    with Image.open(path) as image:
        if image.format != "PNG" or (size and image.size != size):
            raise ValueError(f"Unexpected capture format or size at {path}")
        image.load()
        if max(ImageStat.Stat(image).mean[:3]) < 8:
            raise ValueError(f"Near-black frame at {path}")
        return list(image.size)


def update(path, data):
    tmp = path.with_suffix(path.suffix+f".{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp,path)



def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def check_viewer(page):
    """Parse the inline viewer before replacing either half of the live local review."""
    scripts=re.findall(rb"<script>(.*?)</script>",page,re.S|re.I)
    node=shutil.which("node")
    if node and scripts:
        process=subprocess.run([node,"--check","-"],input=b"\n".join(scripts),capture_output=True,timeout=20)
        if process.returncode:
            raise ValueError("Review script failed to parse\n"+process.stderr.decode("utf8",errors="replace"))


# Keep the dated diagnostic discoverable on every build of this collection.
# 19 Dec 15:24 UTC, #1187 Vale battle capture. Keep the art stage separate.
SNAPSHOT = 'battle-761e7b9203d99b54.png'
SNAPSHOT_SHA256 = '761e7b9203d99b5464c69f03c448a04400283b986977a42ec6a3fcc7ea53456f'
RETIRED = {'battle-8a4086aa51aaf996.png', 'battle-293fa0737f6c9666.png',
           'battle-f1fa9218d6bd6e59.png',
           'battle-ab2415083c88e1db.png', 'battle-df88fac6e3106050.png', 'playback/ClimbSide2.mp4',
           'battle-e879ba572a560fa9.png', 'playback/Crossing40.mp4', 'playback/Crossing150.mp4',
           'battle-ff966945e54d417f.png', 'playback/Pace40.mp4', 'playback/Pace150.mp4',
           'playback/After.mp4', 'playback/Clear.mp4',
           'battle-01fcbb27ebfe42e0.png', 'battle-df9e78b4b50ba738.png',
           'playback/Gap40.mp4', 'playback/Gap150.mp4',
           'battle-5fa6bb71db624e38.png', 'playback/Brush40.mp4', 'playback/Cross40.mp4',
           'playback/Rush40.mp4', 'playback/Rush150.mp4',
           'battle-fadc3db72f7fa1eb.png', 'playback/Teams40.mp4',
           'battle-b00b2099aa2d8ca0.png', 'battle-74ae15f58bd66d2f.png', 'battle-f6922c33d7ef0a41.png',
           'playback/04_bounding.mp4', 'playback/04_hedge.mp4', 'playback/03_contact.mp4',
           'playback/06_casualty.mp4', 'playback/09_armour.mp4', 'playback/12_destruction.mp4'}
RETIRED.update(f'playback/Bough{key}{h}.webp' for key in ('Before', 'Standing', 'Down') for h in (40, 150))
PLAYBACK = (
    ('playback/Rivet40.mp4', '85724b78dcbb72d1f115eb233bd3322c99f0aa2498d561d9259164941890a1df'),
    ('playback/Rivet150.mp4', '99fb70cc7fc9224371bb5114d32191c63345845e225a02e34a28ce09e9297717'),
    ('playback/PassageOff40.webp', '7a0fa3de10c7d41e40031456f4c83b2cb0b33977bbaa356795a490c2483b93de'),
    ('playback/PassageOff150.webp', 'bdd8c158e7b6f62168edc6bccc87f39b930694048faec569ff03d714e42a7b1b'),
    ('playback/PassageOn40.webp', '07cd0849de6ef5595cd9c9888ba6fb8c9bd83eb883033401c977182f19a4eae6'),
    ('playback/PassageOn150.webp', '9b132f46e3902e3bdee302407f8541395253674d6f1da95f9d7c5999d689898a'),
    ('playback/AlloyBefore40.webp', '4f52646593d1c0183ac1710226264311d9f4416ac577378270aca447043816e2'),
    ('playback/AlloyBefore150.webp', '86689505ddccbcd3d3cf2ddf498b11a33c42ee09debd09acf8a637b04d62911f'),
    ('playback/AlloyAfter40.webp', '6e31aad91cf3c61de725fa9530585df1285062fea3a21b48b98a59332c208879'),
    ('playback/AlloyAfter150.webp', '21539c21b531ae2516f20102ae223d255e59d4002d39c0801f36baf5e19d4c2f'),
    ('playback/Fallow40.webp', '46e1ac13b2a31ddfb89c98de22fabbafb959b5118c4ce92eeae1f082e1cd8d27'),
    ('playback/Fallow150.webp', '46d9eb683548311e0df83ab69e7a732e8dfe5dbbf7bd265f06c6d89f0932424d'),
    ('playback/Strata40.mp4', 'eb6395b0ff031e12872e78dbf9d977830e168db99651d1cee336742b8cec1909'),
    ('playback/Strata150.mp4', '383c277219db30106229a51f8c5226d0d7aa975db32c818cf840c1d2ab209ef3'),
    ('playback/SiltBefore40.webp', 'df5c241574d8a34540875b1b8c3ccf6261bbd9bdc2848151f5ae7a255f7bffeb'),
    ('playback/SiltBefore150.webp', '782bd4034a4ca586f94cd86952cdada33b2f9e395791253bee801e3bccc49e73'),
    ('playback/SiltAfter40.webp', 'b9d70d09bf82c80dc49cad6d4c95cee494c029e504368c8b7aff1fd4d6a666ef'),
    ('playback/SiltAfter150.webp', 'b9f6c14876125ea771a49476ebeed3a97ee11576dd2f2a5e7eff71733dc9bbd8'),
    ('playback/SpallHouseBoxes40.webp', 'f5ee8a450c9922f1f2e1aacdcd33220e9ba089dc9ccb529b46b946055f56e103'),
    ('playback/SpallHouseBoxes150.webp', '539a73f11dac9762c2156a3353a6c7411ae2c145c3a6538ca243505643032bae'),
    ('playback/SpallHouseHit40.webp', '403acf09dbbd384ecb43a3343b503dc1f1fb49e28ce32610a2d127088f423a4c'),
    ('playback/SpallHouseHit150.webp', 'ffbf3c717fe48227201e6f1b53b466df89fb30b31a0be746b4fad62edcf7cf9f'),
    ('playback/SpallFarmBoxes40.webp', 'dbca488b0f603ff6266d7f7d1ceba9c71c1dc0fc7d6533c7c068de22a5937a80'),
    ('playback/SpallFarmBoxes150.webp', '3ed8b8e1a3b30f199c10f1398bf786630f1a77804f1dd084856ca8500b900199'),
    ('playback/SpallFarmHit40.webp', 'c7904cf9bcb006b64361b6ae2d94a85a54fd3b31bb603daf587db59c7700b9ed'),
    ('playback/SpallFarmHit150.webp', '827c373b7c3ba36d930c16ea254e1a4384f507b46d73b3797a552a853e7c79e8'),
    ('playback/GunBefore40.webp', '5cb29c89995d807d41df6dadfa8f15bf41fcf0a1e1feab31861700d63a07f77e'),
    ('playback/GunBefore150.webp', 'c299430f2682584a815e085925c5c7c5eb979801637e8b55bff4902efdd764c6'),
    ('playback/GunNow40.webp', 'dcbe18396be94a7544618cce22365e5becdd6c2313c77ce51d2bd71202389a5d'),
    ('playback/GunNow150.webp', 'e68003754754933109d48d33266a28eaf666651db0afe07192b23eddc98f4ddf'),
    ('playback/GunReturnfire40.webp', '1db05a42440f34f852a42e6c1b92f218e5c9b3a2c52fd71c1096ae94f6e061a3'),
    ('playback/GunReturnfire150.webp', '65f8ae23df0509f0d267654e4b3923127c4c9500b9d1abc50a23d416f4ff3fef'),
    ('playback/GunGundown40.webp', 'd13df2b052d03fce2c1df82f850237300aa6ba2f3d8edf22d33228324d882505'),
    ('playback/GunGundown150.webp', '784f1153f925046bc9375a94492759959050928eb8ea0a05f12bedf4341f1dd9'),
    ('playback/RideBank.mp4', 'eae279c52f4eeb77afb07c7eac6ef0c214946af4f23a140a89e3adea79caab30'),
    ('playback/TillWorked40.webp', '5c02a943b088ee17130a65b301b04046d6538c5dd71475bb123adc3a010b5631'),
    ('playback/TillWorked150.webp', 'aa8523412b9f9ac99ef1256cce76ce1c8e04d0300a385ac3e1f13e0175475ef7'),
    ('playback/TillDrive40.webp', '779057cf902db9504a37c86bd758a3d212a1e2d5d619ddc12fe4358acd38e412'),
    ('playback/TillDrive150.webp', '504e78b45758b97685b16d08cfb260f2b6bbd41ba2b17c9f2edb254177e117fd'),
    ('playback/AlderLeaves40.webp', '528cc110151700580efbc40e31e008daca9cfb1c75ef40e41f10f036025e0818'),
    ('playback/AlderLeaves150.webp', 'a1452ce1f1911105116f5b595b904abc51bb0461f40222c8e1f171f7f1860569'),
    ('playback/AlderAcross40.webp', 'b1207ab0347f512153ddfdcf385e362adc780927cc38105b082ddf965ebc318b'),
    ('playback/AlderAcross150.webp', 'dd912f6a1f7077a4d227a9f43033f004464d7606b762efa064f738c44503734d'),
    ('playback/PannierFitted40.webp', '7a04c1f090df61411c8a80307cc8e128bec359d13fca9b85e2e6c53070d1d62c'),
    ('playback/PannierFitted150.webp', '277169749ebe7eedf1bc42c4d0f893909974ffb08c6c64f168155934a0b1e34f'),
    ('playback/PannierHit40.webp', '0c97153a9d57cd9b9981ebb6cc2a9060f7fe5186f7a7f7e1fc1ac89f5d11c140'),
    ('playback/PannierHit150.webp', 'cd792b6df18e4b4a9895484af18974f6707355665ab7eb4ddbb209040a6b7e1b'),
    ('playback/ReedGrowth40.webp', 'b26be2c8f06da9e76a45737b019e64927a96713d7af92a17e2c88843a58ab888'),
    ('playback/ReedGrowth150.webp', '8f3f57aaf14ed7400345948f690ac4be59ef17b658faeaf9fbeac645c4ac3aba'),
    ('playback/ReedAfter40.webp', '4dac3814e33cb8ccb13566e503b44f7ce8ae620db04ccfafff05d0b3cab4724e'),
    ('playback/ReedAfter150.webp', 'f203a3970fc52f7229bc1818cfdc7efc76395fb6b01100ce16470b38516236fe'),
    ('playback/TreadBefore40.webp', '3afdd981fd1390f1a30b84c8d0ca2080774833e0e6821399d8a4068eb5aae990'),
    ('playback/TreadBefore150.webp', 'e6aaebb28be31aa8d70785de33de67e5c5c7bce03522ae078ff4a8803650037f'),
    ('playback/TreadAfter40.webp', '12bde5b52aee6087e5eb0d7e387f517bcb13b7b1d50ac55709824bbecf062eb1'),
    ('playback/TreadAfter150.webp', '340aa4806e39ef29121f32d9bd0e462c30c6162138e97eb1a2547d5d545ce343'),
    ('playback/FurrowOriginal40.webp', '65e8c9c5ee015428a416281632b8d2a7bd60b5e9ff62400cca603957622a21b5'),
    ('playback/FurrowOriginal150.webp', '233d96465b99a27d8710f765a1271ca419943246d11faed0c930c77ab85566a8'),
    ('playback/FurrowRevised40.webp', 'fd657f1c1dc3c31fd17ca8ac44f7524df89c6558537b6dc74aa1f67da2089e72'),
    ('playback/FurrowRevised150.webp', '9b69a4233b0e4a5bedf79d1d0a03950226c3c23f6aefe3c9d0011847c354a13e'),
    ('playback/WattleOriginal40.webp', '608d9351116102d480e5fd39cd3e94b6e20dd400b7f03cebf7231737baec61d9'),
    ('playback/WattleOriginal150.webp', '2628b5c5a30560a99ff25ec307e7db2f78fb422931b88e7a2b5b27a3960bce18'),
    ('playback/WattleStanding40.webp', '8dd97d7d12f7abff3662a5ab24d74fd2647057162ab64f80552555152b5c3295'),
    ('playback/WattleStanding150.webp', '1437545ade4daeed7c86a358e5c46586c89c69ca4a82c81ce99a0b81bec64d12'),
    ('playback/WattleCut40.webp', '88fa1d9c2079786b03c2b52637a8f1bf8fca12e01330e065d49001c711f97c97'),
    ('playback/WattleCut150.webp', '46f6f3531bc57857bd8f59d11e79567beac7df56e902b89ef810140311362e8d'),
    ('playback/CourseHouseIntact40.webp', '181bbe3c0e8afe046e3128fd02c29bbd2a08d0f7bb424770447c89484a0d3bd5'),
    ('playback/CourseHouseIntact150.webp', '11a984a94122cae7fbb14fdfe111268195bbc176c3c66da46dfa322040f71bab'),
    ('playback/CourseHouseSouth40.webp', 'ef36d178d5ab24063d6cd9c54ec73f13b4f50a009d413163cbe1276994ca030a'),
    ('playback/CourseHouseSouth150.webp', 'c26d07aa3ed69b3bca54845d0029e45b3bfcb7d2c35421cf17f69a10aa7209bb'),
    ('playback/CourseHouseNorth40.webp', '5005b4ecc22eb5776547c2c03be25624672c1eb6c8422a2e97e57bf4c810a1d4'),
    ('playback/CourseHouseNorth150.webp', 'f392594e932757321782194f813226f31159a9176040946ff144f64d5bd91fa2'),
    ('playback/CourseFarmIntact40.webp', '550e010ee4b0866164417619a8c4c0532d42472165fc274739f9d282ee8c6863'),
    ('playback/CourseFarmIntact150.webp', 'eecdf240c16e7b8064c062ebd13333f8d70891407385dd883944ea161f7a1b8f'),
    ('playback/CourseFarmSouth40.webp', '33637cb125e4ba0f421f66320b0d651bcfce0217162995ff1c8a6897e51561f9'),
    ('playback/CourseFarmSouth150.webp', 'a280aa7abb0b8e70ed8e1587558b7290ecc03fb21f52e108f9dd662e13fca30e'),
    ('playback/CourseFarmNorth40.webp', 'e1b309acdf3c9cdfe66b943bfd4648a0fa46cd53498bca47ead6640c23f4c6db'),
    ('playback/CourseFarmNorth150.webp', '17001e6b4e7c6eddff1ec613e0261160848e9759905eeb9b3075165663f0b592'),
    ('playback/CoalDayBefore40.webp', '4402172c595dd428e7246de053fc63f0a35a0985a24f8204fb20524f66a9317f'),
    ('playback/CoalDayBefore150.webp', 'eba2ba287f3dd27f2201b1d4433a4ab332a9b404366e65ca60c95683fc66e388'),
    ('playback/CoalDayAfter40.webp', '79f926d1b40668fe782c800e956523d6f69778f66cc86187bef19e6a843de9ef'),
    ('playback/CoalDayAfter150.webp', '0c2a96a660f08bc2d7b527083e96ef2319bd607034f8030085a17a34e8390cfc'),
    ('playback/CoalLowBefore40.webp', '22092259e910805b5d2af5bcdd426fc3fdcfdb1c3720a69208d1cc09fdf58e32'),
    ('playback/CoalLowBefore150.webp', '8ce2a6db379c03cbdc4d92ae5e095c7207c32b41edac725ffec8274ed0e14327'),
    ('playback/CoalLowAfter40.webp', '6aef520620b4096400d204164f2f1be363dd34d139179bfbaa532b4ceb6588a0'),
    ('playback/CoalLowAfter150.webp', '106e89662cceee1180dc5076cfbb56feb43f681a88d2ff1de9286ae8a7a9c869'),
    ('playback/MarlBefore40.webp', '87f3554fb393daba7255e5c6b144f3263925d20c33eb9e564fb109951404f0d0'),
    ('playback/MarlBefore150.webp', '589bc0ac73c95c8705b11bab8b5e2669b2161da9b06eac409800059c8ea28877'),
    ('playback/MarlNow40.webp', '6bf1240c3ba4a94dcf945e1f5ae8722377453b0c5073f51772c3e467aa35eb3a'),
    ('playback/MarlNow150.webp', '4e75193b2d442cddf81344e9aa4cc6c1aa9295ba4f6bb5ccfba05b53f56e4832'),
    ('playback/MarlHit40.webp', '7c0239f99174d9fb1603e31b1ccc68e43bfc93ffa4cb777bf56fb0a65b8cccf9'),
    ('playback/MarlHit150.webp', 'a82d98818d1c08243a84cf946124c8192c7b085828c991c00dbdc34d1a5392c9'),
    ('playback/MarlWreck40.webp', '23e3981d06454f6365188897ed226604f95b517d52e518feab7c5f526fae32f2'),
    ('playback/MarlWreck150.webp', 'd9ff6c5baa1240967a7d4264dea93d57d8ee955ae9f365326627779a9924e2d5'),
    ('playback/MarlFallen40.webp', '91becb74bbd89dd4fe45981a347574dddf4ecda82948cef40ab2e033f1b77a25'),
    ('playback/MarlFallen150.webp', '806d22fde9c91de1b03d47ea4acb7ebd1451b08a8835c2178978b92e4baa5d1f'),
    ('playback/Brew150.mp4', 'e1d87169e4c5bd71f657c25b4ae69b4f0678ba48bf0d587756030259341df0c7'),
    ('playback/Brew18.mp4', '585ef0711c61a5dfe97e3ae972d4326cb596928736da13c5403d948769a2fe35'),
    ('playback/Brew40.mp4', 'dbd3aff20b6b9f507d704e413d23e8046db6d43d4540b95014943806deb28a55'),
    ('battle-34f89560a5949f4b.png', '34f89560a5949f4b622c984cd58d8c123f3eec595cc133b782f0cbf0af06d613'),
    ('battle-7ee4aec2324c566f.png', '7ee4aec2324c566f49ae810d02bde20a02646556a6a0ab41d33c406b13303fdc'),
    ('battle-c150a2f40c5e82e1.png', 'c150a2f40c5e82e170fa254db7d4af164af6ea78f7076f47d22505343d905d64'),
    ('battle-6de708bf9ce75518.png', '6de708bf9ce755180c3ad61ed3c9cb414687584c524191b7ed1dfdd72e46a610'),
    ('battle-34332769d8875fa3.png', '34332769d8875fa3dc2cb883623fe03142cce116c15483f205b3e65ccd7e8978'),
    ('playback/Plant40.mp4', 'cf9f2910621c82f6670d231a19a189ce3aaf5c415341863d98709b3b5cb1b0e4'),
    ('playback/Plant150.mp4', 'cfc631f14b51fcabc36093d2df31c87b165950bd5d6de74619554db259d4e65c'),
    ('playback/PlantRight.mp4', '48bccf307b4becd37fc5202d6396c249f4fc228e11b5dfae05e805f7e521723a'),
    ('playback/PackBase.webp', 'e4994e65ac12f2e5d41ddb7f171aca8b0bad7dcccc9ac8e008207462a387fe79'),
    ('playback/PackFitted.webp', 'f91ba977d7de19d80606d8f52b125f9ee8bd6093cef67fc37853d339198c8d0e'),
    ('playback/Contact40.mp4', '458606ef6b1c9ff8d2269e3a80db4e7458b2ed81526a1269f7768b774673abe5'),
    ('playback/Contact150.mp4', 'b52365b04876f41fd927ad7bdd0e6458765b98012fc008261204a3c9600fe7cd'),
    ('playback/Break40.mp4', 'df462fdb2e066ff46ef0e7940ff8e08631217525186543462539fc28f62e504c'),
    ('playback/Break150.mp4', '5d2232c5063e93c614ecb088321780835c2ed945e7d3df71d31fa150d7916cdb'),
)
BATTLE = 'combat-review-15-dec.html'
BATTLE_SHA256 = 'a2af9c8772636e3c4fe6af6a4ed5ea1fe977c9844852901929d39d9cce6bd1f0'


VEHICLES = 'vehicles.html'
VEHICLES_SHA256 = 'b010e57d6625c3526ddc5e612547bd17c3e7510b97c4816bab7331e4c1a5687e'
EXCHANGE = 'exchange.html'
EXCHANGE_SHA256 = '07a929d28a5d60d2478f99ace9ff676ca61a267b0435327d979064a2acf8cce4'
FIRE_VIEWS = frozenset(f'{camera}.{ext}' for camera in ('close', '40', '150') for ext in ('mp4', 'webp'))
JUNCTION = 'junction.html'
JUNCTION_SHA256 = 'c4c5271ea11e784e8f5bd1f89e35f331d593173988a5cbf88601fd105c1e6f29'
JUNCTION_MEDIA = {f'{h}.mp4' for h in (40, 150)} | {
    f'{sky}{h}-{key}.webp' for sky in ('sun', 'cloud') for h in (40, 150)
    for key in ('before', 'wall', 'fire', 'later')}
AFTER = 'aftermath.html'
AFTER_SHA256 = '9360e548a7aaf7c5dad61d3b12a313ecdbb7967ed0aafefdaab536cd3d14d979'
AFTER_MEDIA = {'40.mp4', '150.mp4'} | {
    f'{h}_{sky}_{angle}_{case}.webp'
    for h in (40, 150) for sky in ('sun', 'cloud')
    for angle in ('street', 'bend', 'reverse') for case in ('parked', 'aftermath', 'burnt', 'mobility')
}
CINDERS = 'cinders.html'
CINDERS_SHA256 = '9414f660b57e48f6fe969bd2d0a04d8c85caf32f7305e93f2b3e8442836b9690'
CINDERS_MEDIA = {f'{angle}_{cut}{h}.webp' for angle in ('side', 'street')
                 for h in (40, 150) for cut in ('earlier', 'film', 'revised')}
VOLLEY = 'volley.html'
VOLLEY_SHA256 = '84db92aaeb8cbee36630d5ef52a52e7ce953dbb551947916f90cba756f88a919'
VOLLEY_MEDIA = {f'{cut}{h}.{ext}' for h in (40, 150) for cut in ('earlier', 'revised')
                for ext in ('mp4', 'webp')}
COOLING = 'cooling.html'
COOLING_SHA256 = 'aeda67f0d64b1c004ca44f89eddea44119a38c2111e62fe8e1a2588a65a80432'
COOLING_MEDIA = {'40.mp4', '150.mp4'} | {
    f'{h}_{phase}.webp' for h in (40, 150) for phase in ('burning', 'cold')
}
SHEAR = 'shear.html'
SHEAR_SHA256 = '5565c139b865bf369f7adb53d965a60f0a6327ce9658d2ddfd2b243f6cbe7e57'
SHEAR_MEDIA = {'40.mp4', '150.mp4'} | {
    f'{h}_{sky}_{angle}_aftermath.webp'
    for h in (40, 150) for sky in ('sun', 'cloud') for angle in ('street', 'bend', 'reverse')
} | {f'{h}_{cut}.webp' for h in (40, 150) for cut in ('earlier', 'revised')}
SHEAR_CONTROLS = {'40.mp4', '150.mp4'} | {
    f'{h}_{sky}_{angle}_{case}.webp'
    for h in (40, 150) for sky in ('sun', 'cloud') for angle in ('street', 'bend', 'reverse')
    for case in ('aftermath', 'parked', 'burnt')
}
TAKE = 'vale.html'
TAKE_SHA256 = '5a34c37980a1d26828409c86e791595245f53a6fe705b584186a6dbbbc565a63'
TAKE_MEDIA = {'40.mp4', '150.mp4', 'cover.webp'} | {
    f'{sky}{h}_{key}.webp' for sky in ('sun', 'cloud') for h in (40, 150)
    for key in (0, 50, 89, 121, 163, 232, 'cold')}
GRIT = 'grit.html'
GRIT_SHA256 = '618606af676381cf3cc82d5781f6219b03653bf95f275d5e2265db2d01b8d50b'
GRIT_MEDIA = {'40.mp4', '150.mp4', 'four.mp4', 'cover.webp'}
SLATE = 'roof.html'
SLATE_SHA256 = '359abdb7e853d9af72e76fe0c7d420faea94d9d6b5c79d7853bb7d2f958d2c67'
SLATE_MEDIA = {'40.mp4', '150.mp4', 'cover.webp'} | {
    f'{state}{h}.webp' for state in ('previous', 'split', 'cold') for h in (40, 150)
}
DRIFT = 'drift.html'
DRIFT_SHA256 = '3253a1f1026403e81d6ea37bf9760ee5ba6b9a9320928a5920aea0c05b7b4418'
VOLUME = 'volume.html'
VOLUME_SHA256 = '05616c460885f59a2d3e090f8d7ab055f93b404c5350ee8a6e0925a4109ccc1d'
RUNOFF = 'runoff.html'
RUNOFF_SHA256 = '0cbd6d461f0204ed9f165b92043973be1a4586107c3c57024a7d9aa2211690db'
RUNOFF_MEDIA = {f'{take}{h}.mp4' for take in ('dry', 'spill') for h in (40, 150)} | {'impact.webp'}
WRECK = 'wreck-fire.html'
WRECK_SHA256 = '938cec0f3f0029b121c1df6098086d6390e18a13c503ab4e06d12b1c05bf25f3'
WRECK_MEDIA = {f'{light}{h}_{take}.mp4' for light in ('day', 'dusk')
               for h in (40, 150) for take in ('old', 'new')} | {'impact.webp'}
MOBILITY = 'mobility.html'
MOBILITY_SHA256 = '2853e764f8259d24ed73b320e08320a4b922c7b870765feb4e10d2ec45d15597'
MOBILITY_MEDIA = {f'{take}{h}.mp4' for take in ('hold', 'roll') for h in (40, 150)} | {'impact.webp'}
HOUSE = 'house-fire.html'
HOUSE_SHA256 = '0b81e2fa4e9fae407cf46f525dabc53a725844f1835fed297dc0ad663b46fcc2'
STREET = 'street-damage.html'
STREET_SHA256 = 'e469216646d8de088109c162d8556baa68b279f39ef7e87c1c8310295b474f10'
CAB = 'cab-fire.html'
CAB_SHA256 = 'cd14938231c0d6fb58db1ca4d08fe2bf8f29971d38739c2a7686dfa02ca7afcc'
BODYWORK = 'bodywork.html'
BODYWORK_SHA256 = '641af825ee6ed6b2736cbe69960e9a495b09eeba8453e138f1a6fe36a1206457'


def linked(path):
    # Check every lexical ancestor, including any leading links cancelled by ..
    return any(p.is_symlink() or getattr(p, 'is_junction', lambda: False)()
               for p in (path, *path.parents)) or Path(os.path.abspath(path)) != path.resolve()


def media_ready(raw, folder, variable, directory, expected):
    # The publisher checks the complete page digest before reading either manifest.
    match = re.search(rb'^const '+re.escape(variable)+rb'=(.*);$', raw, re.M)
    if not match:
        return False
    try:
        media = json.loads(match.group(1))
    except (ValueError, RecursionError):
        return False
    if not isinstance(media, dict) or set(media) != expected:
        return False
    root = folder.resolve().parent/'Court/Organic'/directory/'review'
    for name, digest in media.items():
        path = root/name
        if (not path.is_file() or linked(path)
                or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
            return False
    return True


def bodywork_ready(raw, folder):
    expected = {'truck.mp4'} | {f'{z}-{f}.webp' for z in (40, 150) for f in (1, 22, 42, 58, 75, 120)}
    return media_ready(raw, folder, b'media', 'Bodywork', expected)


def cab_ready(raw, folder):
    return bodywork_ready(raw, folder) and media_ready(raw, folder, b'fireMedia', 'CabFire', FIRE_VIEWS)


def exchange_ready(raw, folder):
    expected = {f'{take}{h}.mp4' for take in ('moving', 'stopped') for h in (40, 150)}
    return media_ready(raw, folder, b'exchangeMedia', 'Exchange', expected)


def vehicles_ready(raw, folder):
    expected = {'armour40.mp4', 'armour150.mp4', 'armourdetail.mp4'}
    return media_ready(raw, folder, b'armourMedia', 'Armour', expected) and exchange_ready(raw, folder)


def street_ready(raw, folder):
    return media_ready(raw, folder, b'streetMedia', 'StreetDamage', {'40.mp4', '150.mp4'})


def house_ready(raw, folder):
    return street_ready(raw, folder) and media_ready(raw, folder, b'houseMedia', 'HouseFire', FIRE_VIEWS)


def junction_ready(raw, folder):
    return media_ready(raw, folder, b'junctionMedia', 'Junction', JUNCTION_MEDIA)


def after_ready(raw, folder):
    return media_ready(raw, folder, b'afterMedia', 'Aftermath', AFTER_MEDIA)


def cinders_ready(raw, folder):
    return media_ready(raw, folder, b'cindersMedia', 'Cinders', CINDERS_MEDIA)


def volley_ready(raw, folder):
    return media_ready(raw, folder, b'volleyMedia', 'Volley', VOLLEY_MEDIA)


def cooling_ready(raw, folder):
    return media_ready(raw, folder, b'coolingMedia', 'Cooling', COOLING_MEDIA)


def shear_ready(raw, folder):
    return (media_ready(raw, folder, b'shearMedia', 'Shear', SHEAR_MEDIA)
            and media_ready(raw, folder, b'afterMedia', 'Aftermath', SHEAR_CONTROLS))


def take_ready(raw, folder):
    return (media_ready(raw, folder, b'takeMedia', 'ValeTake', TAKE_MEDIA)
            and media_ready(raw, folder, b'earlierMedia', 'Junction', {'40.mp4', '150.mp4'}))


def grit_ready(raw, folder):
    return street_ready(raw, folder) and media_ready(raw, folder, b'gritMedia', 'Grit', GRIT_MEDIA)


def slate_ready(raw, folder):
    return media_ready(raw, folder, b'slateMedia', 'Slate', SLATE_MEDIA)


def drift_ready(raw, folder):
    return volume_ready(raw, folder) and media_ready(raw, folder, b'driftMedia', 'Drift', RUNOFF_MEDIA)


def volume_ready(raw, folder):
    return runoff_ready(raw, folder) and media_ready(raw, folder, b'volumeMedia', 'Volume', RUNOFF_MEDIA)


def runoff_ready(raw, folder):
    return media_ready(raw, folder, b'runoffMedia', 'Runoff', RUNOFF_MEDIA)


def wreck_ready(raw, folder):
    return media_ready(raw, folder, b'wreckMedia', 'WreckFire', WRECK_MEDIA)


def mobility_ready(raw, folder):
    return media_ready(raw, folder, b'mobilityMedia', 'Mobility', MOBILITY_MEDIA)


def with_battle_review(doc, folder):
    # Test the paired release before considering the standalone cold study.
    order = (*PLAYBACK, (SNAPSHOT, SNAPSHOT_SHA256), (BATTLE, BATTLE_SHA256), (CAB, CAB_SHA256), (BODYWORK, BODYWORK_SHA256),
             (HOUSE, HOUSE_SHA256), (STREET, STREET_SHA256), (SLATE, SLATE_SHA256), (GRIT, GRIT_SHA256),
             (EXCHANGE, EXCHANGE_SHA256), (VEHICLES, VEHICLES_SHA256), (JUNCTION, JUNCTION_SHA256),
             (TAKE, TAKE_SHA256), (AFTER, AFTER_SHA256), (SHEAR, SHEAR_SHA256),
             (COOLING, COOLING_SHA256), (VOLLEY, VOLLEY_SHA256), (CINDERS, CINDERS_SHA256),
             (MOBILITY, MOBILITY_SHA256), (WRECK, WRECK_SHA256),
             (DRIFT, DRIFT_SHA256), (VOLUME, VOLUME_SHA256), (RUNOFF, RUNOFF_SHA256))
    checks = {CAB: cab_ready, BODYWORK: bodywork_ready, STREET: street_ready, EXCHANGE: exchange_ready,
              VEHICLES: vehicles_ready, HOUSE: house_ready, JUNCTION: junction_ready,
              TAKE: take_ready, AFTER: after_ready, SHEAR: shear_ready, COOLING: cooling_ready, VOLLEY: volley_ready,
              CINDERS: cinders_ready, MOBILITY: mobility_ready, WRECK: wreck_ready, DRIFT: drift_ready,
              VOLUME: volume_ready, RUNOFF: runoff_ready, SLATE: slate_ready, GRIT: grit_ready}
    names = RETIRED | {name for name, _ in order}
    reviews = [key for key in doc.get('reviews', []) if key not in names]
    for name, expected in order:
        if (name == BODYWORK and CAB in reviews) or (name == STREET and HOUSE in reviews):
            continue
        if name in (VOLUME, RUNOFF) and DRIFT in reviews:
            continue
        if name == RUNOFF and VOLUME in reviews:
            continue
        if name in (MOBILITY, TAKE) and JUNCTION not in reviews:
            continue
        page = folder/name
        try:
            if not page.is_file():
                continue
            if linked(page):
                warnings.warn('Skipping linked review '+name)
                continue
            raw = page.read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected or (name in checks and not checks[name](raw, folder)):
                warnings.warn('Skipping unverified review '+name)
                continue
            reviews.append(name)
        except (OSError, RuntimeError) as error:
            warnings.warn(f'Skipping unreadable optional review {name}: {error}')
    # Enforce these pairings after verification, regardless of listing order.
    if AFTER in reviews and TAKE not in reviews:
        warnings.warn('Skipping '+AFTER+' because '+TAKE+' is unavailable')
        reviews.remove(AFTER)
    if SHEAR in reviews and AFTER not in reviews:
        warnings.warn('Skipping '+SHEAR+' because '+AFTER+' is unavailable')
        reviews.remove(SHEAR)
    if COOLING in reviews and SHEAR not in reviews:
        warnings.warn('Skipping '+COOLING+' because '+SHEAR+' is unavailable')
        reviews.remove(COOLING)
    for name in (VOLLEY, CINDERS):
        if name in reviews and COOLING not in reviews:
            warnings.warn('Skipping '+name+' because '+COOLING+' is unavailable')
            reviews.remove(name)
    for name in (EXCHANGE, VEHICLES):
        if name in reviews and CAB not in reviews:
            warnings.warn('Skipping '+name+' because its cab detail is unavailable')
            reviews.remove(name)
    if reviews or 'reviews' in doc:
        return {**doc, 'reviews': reviews}
    return doc


def publish(doc, folder=SITE):
    """Commit the complete, validated collection last. Ignore unchanged refreshes."""
    if folder.resolve()==SITE.resolve() and set(doc)-{'reviews','changes','movies'}!={'items','featured'}:
        raise ValueError('Use showcase.rebuild() for the live gallery')
    doc = with_battle_review(doc, folder)
    template=(HERE/"gallery.html").read_bytes()
    # View order sets the first image, so a reorder is also a publishable change.
    doc_bytes=json.dumps(doc).encode()
    version=hashlib.sha256(template).hexdigest()[:12]
    revision=hashlib.sha256(doc_bytes+template).hexdigest()[:16]
    header=f'window.artNow({{"revision":"{revision}","template":"{version}",'.encode()
    target=folder/"latest.js"
    page=template.replace(b"__VERSION__",version.encode())
    if not (folder/"index.html").exists() or (folder/"index.html").read_bytes()!=page:
        check_viewer(page)
        update(folder/"index.html",page)
    if not target.exists() or not target.read_bytes().startswith(header):
        timestamp=datetime.now(timezone.utc).isoformat()
        update(target,header+b'"date":"'+timestamp.encode()+b'","data":'+doc_bytes+b"});")
    print(folder/"index.html", revision)


def decode(raw,template):
    head=b"window.artNow("
    if not raw.startswith(head) or not raw.endswith(b");"):
        raise ValueError("Use the full gallery build")
    page=json.loads(raw[len(head):-2])
    revision=hashlib.sha256(json.dumps(page["data"]).encode()+template).hexdigest()[:16]
    if page["revision"]!=revision or page["template"]!=hashlib.sha256(template).hexdigest()[:12]:
        raise ValueError("Rebuild after a template or data change")
    return page["data"]


def refresh_review(folder,amend):
    if folder.resolve()==SITE.resolve():
        # Individual asset scripts once spliced comparisons into the viewer.
        # Re-select from their current render files instead of retaining history.
        from showcase import rebuild
        return rebuild()
    from hashlib import sha256
    current=folder/"latest.js"
    old=current.read_bytes()
    template=(HERE/"gallery.html").read_bytes()
    # Allow one verified layout migration from the earlier, single-page viewer.
    previous=(folder/"index.html").read_bytes()
    token=json.loads(old[len(b"window.artNow("):-2])["template"].encode()
    prior=previous.replace(token,b"__VERSION__")
    doc=decode(old,prior)
    def image(src):
        raw=src.read_bytes()
        link="media/"+sha256(raw).hexdigest()[:24]+".png"
        dest=folder/link
        if not dest.exists():update(dest,raw)
        if dest.read_bytes()!=raw:raise ValueError(link)
        return link
    amend(doc,image)
    if current.read_bytes()!=old or (folder/"index.html").read_bytes()!=previous or (HERE/"gallery.html").read_bytes()!=template:
        raise ValueError("Concurrent review update")
    publish(doc,folder)
    if decode(current.read_bytes(),template)!=json.loads(json.dumps(doc)):raise ValueError("Check publication")


if __name__ == "__main__":
    from showcase import rebuild
    rebuild()
