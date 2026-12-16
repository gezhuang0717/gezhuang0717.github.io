#!/usr/bin/env python3
"""Build a public-file-only JYU release; preview, apply, verify and roll back via SSH."""
import argparse
import concurrent.futures
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile

BASE = "https://users.jyu.fi/~zgexy/"
LANGS = ("", "fi/", "de/", "ja/", "zh-hans/", "fr/")
DATA = ("ame2026.json", "nubase2026.json", "ame2026-reactions.json",
        "nuclear-states2026.json", "ame2026-source-manifest.json", "daily.json")
CRITICAL = tuple(p + q for p in LANGS for q in
                 ("index.html", "lab/index.html", "daily/index.html")) + tuple(
                     "data/" + n for n in DATA) + (
                     "js/daily.js", "js/nuclide-chart.js", "js/nobel-of-the-day.js",
                     "data/nobel-laureates.json", "data/nobel-directory.json", "react/index.html",
                     "constants/index.html", "constants/physical_constants.csv",
                     "constants/reference_masses.csv", "constants/calculation_conventions.txt",
                      "constants/constants_by_edition.csv",
                     "js/lab-calculators.js") + tuple("fr/" + page + "/index.html" for page in
                     ("research", "publications", "talks", "facilities", "games", "projects", "group", "posts", "cv"))
TEXT = {".html", ".js", ".css", ".json", ".xml", ".txt", ".svg", ".csv",
        ".tsv", ".geojson", ".webmanifest", ".mjs"}
ALLOWED = TEXT | {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico",
                  ".pdf", ".woff", ".woff2", ".ttf", ".otf", ".mp4", ".webm",
                  ".mp3", ".ogg", ".wasm", ".map", ".bin", ".zip"}
MAX_TOTAL = 950 * 1024**2
MAX_FILE = 55 * 1024**2

def sha(b):
    return hashlib.sha256(b).hexdigest()

def http_payload(blob, encoding):
    """Do not accept raw gzip bytes as ordinary HTML or other public files."""
    encoding = (encoding or "").strip().lower()
    if encoding == "gzip":
        if not blob.startswith(b"\x1f\x8b"):
            raise ValueError("Invalid gzip response")
        # Bound decoded payload size, including for unexpected server responses.
        with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
            body = stream.read(MAX_FILE + 1)
        if len(body) > MAX_FILE:
            raise ValueError("Oversized decoded response")
        return body
    if encoding not in ("", "identity"):
        raise ValueError("Unsupported Content-Encoding: " + encoding)
    if blob.startswith(b"\x1f\x8b"):
        raise ValueError("Gzip bytes served without Content-Encoding: gzip")
    return blob

def safe_name(rel):
    p = PurePosixPath(rel)
    if (str(p) != rel or p.is_absolute() or not p.parts or
        any(x.startswith(".") or x == ".." for x in p.parts) or
        "\\" in rel or any(ord(x) < 32 for x in rel) or
        p.suffix.lower() not in ALLOWED):
        raise ValueError("Unsafe or unexpected public path: " + rel)
    return p

EXPECTED = {'CoN_PT/de.html': 'bf9ec3d289bb196b1c23c4effa7f26f7b87b4f7a62c0b54a33df2687a37cc60e', 'CoN_PT/fi.html': 'bb0d4e63fd2b73d1be29554399bdce01bf7cc8578c456138ec207acc5e5d602d', 'CoN_PT/fr.html': '3abd381af7499020dc3b45cacbd08baaa865ccf105d2e90cf318d3726da18427', 'CoN_PT/index.html': 'd9df64e48d33ec9502d54a45c2c511c32a1548affe92e3b1a4af45edb752c3ef', 'CoN_PT/ja.html': '82c3f74d2dfc88e86a56d67357c99f5a8bc0e453282b22bbc4f566afa2323ad0', 'CoN_PT/zh.html': 'afedb1e3e4df2c3d57dd097feb075cabeeac705d45b044788042a9c47c079fda', 'css/chart-user-data.css': '6b4b5e2d18689b5625e3cabbfdf413073b58cf87d70bfa25a82f2f3dd1a3d1c1', 'css/chart-workspace.css': 'e25ac469e7413947b76f0e15273512beccefe4e997215bb6cf3ea2d46ac9da1b', 'css/extended/zg-rainbow.min.ff5c5df2f12c9607a58cd8606d80d81955bc55b0ae565af5ebbba17b7f55e4b0.css': 'ff5c5df2f12c9607a58cd8606d80d81955bc55b0ae565af5ebbba17b7f55e4b0', 'css/figure-style.css': 'd5ece12eccd209daa35748c17ca0a8d506da300d6734a8e6c32b3a308b509c90', 'css/main.bundle.min.77173c820c0a165b96a954a7f242b11fc0afe947276f228efc3b1567263d349e.css': '77173c820c0a165b96a954a7f242b11fc0afe947276f228efc3b1567263d349e', 'css/nuclear-3d-studio.css': '65769bbdb14a839ce12cd69d91bcb4422d82b3687db8728201bf18395db7540e', 'css/nuclear-card-expansion.css': '71fa473adc65379059bf38e85e1f07d7e864b2e9a440aab32cc0d8c2b2d8a11b', 'css/workbenches.css': '7203a91509e7a0e7937641f44f1c9063e9ba02e78e74584711d6da7fe92bc8ca', 'data/ame2026-covariance.bin': '465f12dd11f09659f2816e78a13392f7d4eba9e94040a8194f5169e54e1525db', 'data/ame2026-mass-full.txt': '475e2b8e092ccb12855a2e0f56e51bbc72af797aaa385f173ad5afb4ec0ebe45', 'data/ame2026-reactions.json': '36532bd6933053cb7fb0af815a0b36f711a8e7feb9405d75b633a39ac4902d5e', 'data/ame2026-source-manifest.json': '49bfb7880c55fcda33592569781c216ea4c1bde2dfba342fe865db8050d9338b', 'data/ame2026.json': '18d1452facfd3fa4b505c82ac9e8afaf179c085baf0e23ad57f42f2e0c16f612', 'data/chart-states2026-excited.json': '8aeb2d2d3199c59c900046eedb774093a2c2aa14c4616b82bbfaebcf5235026f', 'data/chart-states2026-ground.json': '792fd1346c9323f5462a91d9576f1e7739138bbb77dec07afe7abd516058785d', 'data/examples/nudat3/AME2026_Q_EC_proton.csv': 'fc7baa3a59c949fec039d5eb737a1f4b4e80e09cf22f65bbbfa67e9c43cb0610', 'data/examples/nudat3/AME2026_Q_EC_proton.txt': '60913844b8dff9fdccfb86c39a1e36d3c6f0f8f0ebec4d6fa8e70c12eea5bfc6', 'data/examples/nudat3/AME2026_Q_alpha.csv': '1f59772d4a19777146ede49f7ddbb26bab1f9f31c0b18c625c81545f4f3a60bf', 'data/examples/nudat3/AME2026_Q_alpha.txt': '281cb46c2449b42dd3a23aa3b5a982ff237d06a41dc8885d71e4e1d831af7e2a', 'data/examples/nudat3/AME2026_Q_beta_minus.csv': 'df34f6d163361078439766a13a7e72d115e96954685fe097de4ed4cfeb271ebe', 'data/examples/nudat3/AME2026_Q_beta_minus.txt': '3c9156891c4d3e9f0b5e97f38ee7e4bac772078f0502ecb3f18b41ef9823badd', 'data/examples/nudat3/AME2026_Q_beta_minus_1n.csv': '4ea5a5b037cc42d261a4937da7a997b02bd52b5b0db5093c89a1c4e17b5cc4d9', 'data/examples/nudat3/AME2026_Q_beta_minus_1n.txt': 'fdcb0ab37471a6cd81b8bb3ac3f16a567698fc0bb6ec604eb7ae2b76472093d5', 'data/examples/nudat3/AME2026_Q_beta_plus.csv': 'c9766d5c5c6d973485aa3cbbb5b7b01709d29a1d9985a6a1c7bcda55b6981349', 'data/examples/nudat3/AME2026_Q_beta_plus.txt': '6bb442a8ff1ea8d1a3e3c5ef1ccc76acf09c515beef7d24ba238cd1f9a40b5c5', 'data/examples/nudat3/AME2026_Q_d_alpha.csv': '3eb4ad7a5fd3d1d062cea3188400a274897f391f5493d9e7d35d58bd663d914e', 'data/examples/nudat3/AME2026_Q_d_alpha.txt': '6d3b84d212c9d49fb9fe8d073611078fd673d1ec05812ebf48c5be3be4031a92', 'data/examples/nudat3/AME2026_Q_double_EC.csv': '51b1baa64572f96016aa166e32d026434978f8aeb934567dae7038f02dd5957b', 'data/examples/nudat3/AME2026_Q_double_EC.txt': '6574c677d7475be66a6a4eef6931406f318ae893ceee438afdbde724abba406c', 'data/examples/nudat3/AME2026_Q_double_beta_minus.csv': 'f9667f0e35ca1dad7a128e1894f61bc7525609aec923b8598b9b3050723663e5', 'data/examples/nudat3/AME2026_Q_double_beta_minus.txt': '12c84fbce43c83759df78d6d9246657f09ae9975ecdae435d278f4cf35dfdcf9', 'data/examples/nudat3/AME2026_Q_electron_capture.csv': '8ce96a0ad79fbae00e85f209455c0a32eff87f12ea2c103c34cd6e75ef531d41', 'data/examples/nudat3/AME2026_Q_electron_capture.txt': 'c9fa40154fbf3254c06c0975410eb97090b16e15126581913c8192b539fb8973', 'data/examples/nudat3/AME2026_Q_n_alpha.csv': 'f1c170b95c99e2d1bfe64b57be0608d9092e630c37cb304272751b266e1ea076', 'data/examples/nudat3/AME2026_Q_n_alpha.txt': 'ec5506211f0f1bb6db5eb8e6c775f050efe4db1572007b1ffdaaea5d4558910c', 'data/examples/nudat3/AME2026_Q_p_alpha.csv': '1072ec4144fbe69f121f6ed576ec7fbf63a8339e2c10fddc4caf7982a6edd34d', 'data/examples/nudat3/AME2026_Q_p_alpha.txt': '167fd474a089b3983971daae3c83e1405fa2636afeef419e61cecb3518240022', 'data/examples/nudat3/AME2026_Q_quadruple_beta_minus.csv': '3140c5a2f45f509dec8ed1e22675db8ba3daa76ccf4d269b3da461925754a8c4', 'data/examples/nudat3/AME2026_Q_quadruple_beta_minus.txt': '4c7519658e1333b4228fea2952450dbc73d16bc696ec06049049c31135e481bd', 'data/examples/nudat3/AME2026_S2n_scientific_example.csv': 'da7dcec0c739bd419ed173922e23bc14a71b1b4a2a5cd1c1bd64290669f9dec6', 'data/examples/nudat3/AME2026_S2n_scientific_example.txt': 'a820cf3e8fe72313595e1ddb50255273f8f38064826246fd6e443ad51c0733fc', 'data/examples/nudat3/AME2026_binding_energy_per_nucleon.csv': '2afeef3bf79a2c6bfd01bb2512aa6ed9763c840add22666c37c434bc6040f909', 'data/examples/nudat3/AME2026_binding_energy_per_nucleon.txt': 'cba7996c1315387b8117106bc4dcd1167f02893d4d8cc64141d2f74e216d0da2', 'data/examples/nudat3/AME2026_derived_BE.csv': '01d88635081724945f498b10a368b4fd11639dd75ef1c21ea6ff55b290d938b6', 'data/examples/nudat3/AME2026_derived_BE.txt': 'c3c7f0a56b68e1fcb1cf651353ebd4fc10a8ec4d70fa48f6b8aaf5d4c537927a', 'data/examples/nudat3/AME2026_derived_D1nS1n.csv': 'ca95912b5bab5bac13bfc05e486d9efd0dc00f7cb820028ce5fe1eae7671e4e3', 'data/examples/nudat3/AME2026_derived_D1nS1n.txt': 'aca2d754c11cefeff99273cc2401090dc84f45fe79e4e75b3032519ac23cab60', 'data/examples/nudat3/AME2026_derived_D1nS2n.csv': '549414d93a6b694d86b9f64d523749f99654b8204f177ea72f8a8ef2a35ebac0', 'data/examples/nudat3/AME2026_derived_D1nS2n.txt': '7a57e6f261b2bbfbc0493f6f1013cbbeac17ba4b54b20a5447e7333ec9a445f2', 'data/examples/nudat3/AME2026_derived_D1pS1n.csv': '6f92485385e18e305749bedb1c36fed8e5587b74a3ac770f62603c8ad59cf142', 'data/examples/nudat3/AME2026_derived_D1pS1n.txt': '14465c97b9a612a11282bcc0f6e064f1dc652b0ea40e755634fe2b2857341586', 'data/examples/nudat3/AME2026_derived_D1pS1p.csv': '43879c21583ad4900afe22d33bdcebac20fed0a3ea90f6fa9ea6a93907a95c4b', 'data/examples/nudat3/AME2026_derived_D1pS1p.txt': '8e08dc5e478354ab3837e0091b62c15dcb5caf97acf7bcf7229ae3d117282088', 'data/examples/nudat3/AME2026_derived_D1pS2n.csv': '8cb56fed580c03b501f0ffcb7f9ca6793baa02a51ded6a41668b8cf616f15c7f', 'data/examples/nudat3/AME2026_derived_D1pS2n.txt': 'a026327c79ef1a5a04f4166e71712102baff13710ef5de53c6deab775f4b4213', 'data/examples/nudat3/AME2026_derived_D1pS2p.csv': '253430b6a34bfc8e0382b3b896234218168d276284e9b165226734d32a8a09d5', 'data/examples/nudat3/AME2026_derived_D1pS2p.txt': '616e21f82023a13c584439cf8a58b3ead6cc4ece7ef6f837fe5137d71192d603', 'data/examples/nudat3/AME2026_derived_D2pS1n.csv': '23299f20151fb7a62ef2bd8b06aa3e6897aae0582dbda953b453aa64436ef607', 'data/examples/nudat3/AME2026_derived_D2pS1n.txt': '0a79cc9f868f69249f36b5e925d59e994677b94836fa664117e676055b9f3351', 'data/examples/nudat3/AME2026_derived_D2pS2n.csv': '7b67f5501cc59f9031bc1d9df16d7ebbe4d2f283290840f15cd2164973a56759', 'data/examples/nudat3/AME2026_derived_D2pS2n.txt': '98b9c33bb30634524c08d732359dc6a025d07991bed4855005bd748114a62cdb', 'data/examples/nudat3/AME2026_derived_Gplus.csv': 'f84b322e85b96bcc58e7ea150ac43d084e50d02ec2e27e51843f792ed6030224', 'data/examples/nudat3/AME2026_derived_Gplus.txt': '7791a58f3bb14dea6ce2092ab1bc6846446a7eb3f0ddd1a7a8c8f5551b956408', 'data/examples/nudat3/AME2026_derived_Gsym.csv': '8edf6e05249e056d862e058825b3d68745375b3165161a8744ec5f01f87f86f5', 'data/examples/nudat3/AME2026_derived_Gsym.txt': '2981e47a6abc840cc684b573e3d8d18408b92ef7d4fe4a50f7f3ee448acd49b8', 'data/examples/nudat3/AME2026_derived_atomic.csv': '6eee443675b831630b275a30dab856c08972e4c8e044d780f6c9e157fc2716ec', 'data/examples/nudat3/AME2026_derived_atomic.txt': '778abbf92fbb1cd7d52246c4f9f8475037ece35419f9087ad96b18b50ef7bf64', 'data/examples/nudat3/AME2026_derived_d2n.csv': '1a278adbf758d1316ca82e49b29597a6099e8de301cda308ccc9555c13fc4075', 'data/examples/nudat3/AME2026_derived_d2n.txt': '4f910817fdc8aebe13287cc5fb2eb6974ee236c939b3c5373612f9ba316e04b1', 'data/examples/nudat3/AME2026_derived_d2p.csv': 'b55c42c095c3e9e3c6baa25cec6e1d2a785441a04b07e0110984d87bc63b89f0', 'data/examples/nudat3/AME2026_derived_d2p.txt': '0f9ccab4d3d6d9ce15520ce78e56f79969c613c5308b7238e0cc7918e422a83f', 'data/examples/nudat3/AME2026_derived_d3n.csv': 'b04b83c9a9ba3fb3a7626752012db4261bd372c4eae7ed609203726edb6a3ea8', 'data/examples/nudat3/AME2026_derived_d3n.txt': 'dfb74b03befcc3558c783216d809667794725cd35cd086760424b6d9a37dbaa2', 'data/examples/nudat3/AME2026_derived_d3p.csv': '20d77d0fa783933edefdf30e5e0b87002ad63c276b17bfe051b2c046003cd4fd', 'data/examples/nudat3/AME2026_derived_d3p.txt': 'c3802f0643a8f2f714245f4df77fbb5b8ed5fcb7b7e494a64dfb61fad1da315c', 'data/examples/nudat3/AME2026_derived_d5n.csv': '92fd81c81e915e4c9f8f0609486abcc446806b649b12479c70ab760c241893bd', 'data/examples/nudat3/AME2026_derived_d5n.txt': '4959706c5ea5b97ac579b58016522d969ed3c52955457b5360a65a1381c67ced', 'data/examples/nudat3/AME2026_derived_d5p.csv': '336d57fa8684ec4b6fbb23bece138e77e8d6455ee04c7a2650a0b78424adcf29', 'data/examples/nudat3/AME2026_derived_d5p.txt': '5551b976cd2ce614d24d63ac60c401a1d4059ecf6ef8fae5919d2fdaa5914f95', 'data/examples/nudat3/AME2026_derived_q2bp.csv': '8d935beeb41117560d04ccba008ad146a453b768f97f8eff7b36d626a280e38f', 'data/examples/nudat3/AME2026_derived_q2bp.txt': '5688aa7891f85a5815f6711c39253e41fc0b41cde55fd259f24cf839fe95a85d', 'data/examples/nudat3/AME2026_derived_qecbp.csv': '8bb3fb6d4ca6b3580a3b106d51f71c04e6cc8b7f32818b1fb3b40303b9c662b4', 'data/examples/nudat3/AME2026_derived_qecbp.txt': 'bd7b9d46e99bf2396748c187bd9efeb35d25dd1df2d712eca5e9ab9a046411af', 'data/examples/nudat3/AME2026_derived_wig.csv': 'd720e41b3ca65585d25c7ec676be063fc19248172f29cb8bd50fde540f90586a', 'data/examples/nudat3/AME2026_derived_wig.txt': '9f31488e5b6de434fde6b12968d77491f74a84d9fe89c2a16a67f8111f7b280d', 'data/examples/nudat3/AME2026_full_evaluated_columns.csv': 'da9a7bad56107e6943a32037db112db821bd1794cc843dc23753f420bdc3b8c5', 'data/examples/nudat3/AME2026_full_evaluated_columns.txt': '3c91d8d57c96dfaaa97d58dfb080deb7ced7f3cebdd8407a39f627f0b320c003', 'data/examples/nudat3/AME2026_ground_state_mass_excess.csv': '606b86349d4b12b6e354ae3f7e4b881f8d8c7b9eec1e1bc47b29da2bc3606112', 'data/examples/nudat3/AME2026_ground_state_mass_excess.txt': '182ed987872e8fd5344252a4cf0e22ca783f7dc3f7213a27bb128a9333713e50', 'data/examples/nudat3/AME2026_neutron_separation_energy.csv': 'ea5a3d4e1d3649d98ec9d20ebf1ba0e65431d3adde8ece5774f6eff1c3ac3656', 'data/examples/nudat3/AME2026_neutron_separation_energy.txt': '5354d2d677121b9e635ed3b1130cf1d2dc4314c856f34f1f987dbab59aa050fc', 'data/examples/nudat3/AME2026_proton_separation_energy.csv': 'c4f20d99be884c742f5ea7a7e284440b3c643292f96dcd00d3816bb21db0e4a6', 'data/examples/nudat3/AME2026_proton_separation_energy.txt': '693a01e7ce0b6f4773f3bd32c71907e8df1d8a9285ed46225c936e3892878303', 'data/examples/nudat3/AME2026_two_proton_separation_energy.csv': '4704781751c1de25c064f366cfe39d36a0fb35f480843b76c368da9069b41c51', 'data/examples/nudat3/AME2026_two_proton_separation_energy.txt': '1650d59deb3c7b5003f4b73b975b8c4f837df99dfe5a077cd64da85ef51461c7', 'data/examples/nudat3/Li6_11_AMe2026_halo_charge_radii.csv': '71b6500c1ba5831058c4dea2e779bb188e9dcea7369a4cdd8c6699dec4713605', 'data/examples/nudat3/Li6_11_AMe2026_halo_charge_radii.txt': '70b60f64732b372c4e1b2164b19c301bd1df0044281724fae5edacc65df7d51f', 'data/examples/nudat3/NUBASE2026_all_state_columns.csv': '835fbf0cd0c70c2b17a3fd22eb2e5e0fefb9115e4f7f5a3c0a5e9a172e2dafe0', 'data/examples/nudat3/NUBASE2026_all_state_columns.txt': 'ec7633c669ceabaf337702b38d139399961569cef980f66db407ccce221e0eae', 'data/examples/nudat3/NUBASE2026_ground_state_half_life.csv': '31c91dbf11f6023569468cad466e9a29f280d35b80e2fdfcb4782a5be02027fb', 'data/examples/nudat3/NUBASE2026_ground_state_half_life.txt': 'bfdf7367d9bf6346ca22b58af83f089ba7e5580cde13e5b5d205d64bd204ef0c', 'data/examples/nudat3/UserScenario_100Sn_S2n.csv': '798a083cb49b475fdf15076b43f737700866cc56a4815508494a0055fa2a6474', 'data/examples/nudat3/UserScenario_100Sn_S2n.txt': '8925ff7f7e6f15ae105d0e665d8f13183bc62e50337938bb05e7bdb968e3c618', 'data/examples/nudat3/UserScenario_94mAg_Ex.csv': '539be2a4133d38235c9d4fd07c8fdf1fdc1f7392b8e230f77a0e42ff28572aca', 'data/examples/nudat3/UserScenario_94mAg_Ex.txt': '6858cab4848de1d8be11e2e54676875582b8dc2ace985f39e08883365a53d5ef', 'data/examples/nudat3/catalogue.csv': '62f313d4588d8af66f7d1b1bba7b409d67357d69f5d1eb1bebeb89599490a7d8', 'data/examples/nudat3/catalogue.txt': 'fe65e11a6f78671b0ee3c9045d138f0e60ca87f4560202974139d567ca8eddd3', 'data/examples/nudat3/example-guides.json': 'ad9b3eb0b55c8ea4c6f8588f44bb4bd5f9d5a42abff696867017f0cfda04b379', 'data/examples/nudat3/mass-filter-recipes.json': '79eca17e5534e50b291c228d0efe110c1292fa356eb6973b9bb8f3a4db59efdd', 'data/examples/nudat3/primary-evaluated-manifest.json': 'e429f0a5aed7b8173aeeeacf1c1e40797b106b403d3298c2b17e13b9a6037d01', 'data/examples/nudat3/scientific-presets.json': '53d34fb5defc3e3b1ac3caa8dc64c6351ceba10cd40ef520fb8f9bfa96579019', 'data/nubase2026.json': '72ad34e62c08c9b892b9cf6cafdb2dae4fd919422882bded41c87606c9c83ff7', 'data/nuclear-states2026.json': '0844bff5286b4e726467b642994a4910111919502e6cd4c3a632fcee28b565ec', 'data/periodic-table.json': '0bdfb9b5ce1169ad392f113adb4bcf2df73c0f0fe782ef3ce9b437de80e963d8', 'de/games/index.html': 'ee02e41331fed2fa0d9bc9a94f8842197bfe8045dc4e26a06f2de3cfbc66a12b', 'de/lab-panel/index.html': '3f506bf924bbd6ac5bff4c29d22153a7e63d8a75e7d958cc19e986608d3737d1', 'de/lab/index.html': '44cab9133ef495a06434a2f23840096c02644871e0ec9aaa49da7f97bac2b7fb', 'fi/games/index.html': 'e239d281e20107875111fc113ae5e0eb97e205851391fb912454cc92a4979e9c', 'fi/lab-panel/index.html': '04506d39ec3903fd1e40396c5a116f59ba5afb14f89fff793711a9d552a850a7', 'fi/lab/index.html': '578140f8c0db816815559279e7ff41ca07c22fbe8c0d3874f9502941ec339a07', 'fr/games/index.html': 'b97abf7ff437dc86d6075d72c515125a24a473e3ff17bc747b13f80b20f89329', 'fr/lab-panel/index.html': '474fab85398a4c2ba070cb26da572cc3b38027c06cb06433cac8f34a8f3c8996', 'fr/lab/index.html': '14c2a2c84245553d2aedb4379cd424e890bca621891e61d69bafe76648ceeb09', 'games/index.html': 'e91cd57b6d35d5b87c8da676d54aee9b2e7945f8658789a4e7004ec040392f90', 'ja/games/index.html': '9d02d3769219bc7147619d05f19f89eefbb54af28d7414acd4a1b4213064f322', 'ja/lab-panel/index.html': '1754d46b4d27917784182771840e0935e7da588d40935aff4b7bcf13e9798083', 'ja/lab/index.html': '86336277548289ed8e00d9ae727836daace1299c7cd52370aff1e36a6e8a5e51', 'js/ame-display-precision.js': '3bb0056ce54def640a78c542eb79a9e8ac514dcd510c6472c2830d44d52b38dd', 'js/ame-evaluated.js': 'a48ad63351f168f47960ed420b325933a32b9edfc8c7ae4eb64950115bf0bfb6', 'js/appearance.min.8a082f81b27f3cb2ee528df0b0bdc39787034cf2cc34d4669fbc9977c929023c.js': '8a082f81b27f3cb2ee528df0b0bdc39787034cf2cc34d4669fbc9977c929023c', 'js/calibration.js': '4086077da10ba9c7719b0902a9af1ae4288bf2669c81bbd8f35abee76017d89a', 'js/chain-plot.js': 'f9a8a22e7c11653b69ee6fa62caf266c9d59d6240442569b626c2ab0c93aee8f', 'js/chart-classes.js': '74fb53f96682c1c5fe1eec291a22019adcc0a8a2638581d2fde30c5b6a4af861', 'js/chart-export.js': '42042f28fbff3f6174bc96797e3ca85fa2f1ebaa1376cb96f04aa25bb77c78f2', 'js/chart-stats.js': '9df5c720a6c5b26d2094adeffb2f71d238a85dc48343da95f86343fa8ffe2461', 'js/chart-typed-data.js': 'd50db52b2a10e965a85b2b6ce14b6900ec048843d77ba4df1e86d94b9b319105', 'js/chart-user-data.js': 'dfb1c359e7346611a224c3116bea4f2dadb98dfa5de148f08f497e7d84bb8e2e', 'js/chart-workspace.js': '614d70f012d2e0f78df3b592abf65b45ebe6b6f604dab65ff7ac444dac468f1a', 'js/decimal-controls.js': '6c82fa0dea9c9820ac3d20bb5783767ac1cb23efc1d209e1a51b6f183c17208f', 'js/figure-style.js': '5408319812c444622b8132387b7bc6cf6f448e559735283a0f6c41bcb7e2c32c', 'js/games.js': 'f1f741cd166e3e7628cf79ed41ff4402bcae8e1898534bb981963b4b4fdf2537', 'js/glossary.js': '7552fded2f60b27f07e8ec92fb136af79ec111c2b1c0b48fbcf681f1a4a77175', 'js/independent-panels.js': '4cb3db5e4d5e20a8f63250f3a9e5dd188c217c83f790d4cb0398bfd6b49d89dc', 'js/lab-calculators.js': 'aee4ac733b4aa8adeabb8c590303ceb3ff3e2b26930c604bd2ca8b48f35b5ac6', 'js/main.bundle.min.d4b727caf411cb5c3b421d0d427ed1e3daeafe0d04840327efad4978430edb8c.js': 'd4b727caf411cb5c3b421d0d427ed1e3daeafe0d04840327efad4978430edb8c', 'js/mass-quantity-menu.js': '4c45c666db87e5425051a8f953db85a6b51b1014bcca104fbcaee3bb01678d02', 'js/mass-surface.js': '3cc5280e2ecadf6c7802940c68dd18f46c7d6d7d357bf6dfc1007b60659be16f', 'js/measured-masses-ui.js': '4d6f66605af902c73a8c396472e8ddcaa68a5998a936712ebb2c920598d29c4a', 'js/measured-masses.js': '90b0aa311a8db4b361f505c4f83fe6323910cac21a79d7ca54d8eaa8a264b5d3', 'js/nuclear-3d-core.js': '5142772f5362857fc5946ef422daff8b8804544fe9a41869acceda4cda3e15e8', 'js/nuclear-3d-render.js': 'a9d1da545656a3e9ce145b916879a48a90074cf9be1c29bc96e7108260b5f9be', 'js/nuclear-3d-ui.js': '02db2b70e55bc43162a917e61029e5fb66e7e3c1aaa560696ce39921575c015f', 'js/nuclear-card-expansion.js': '5ca69e74c8e4316ff62866678a8a29b5e270f9575b17d88d2178b69426b5273d', 'js/nuclear-reference-evidence.js': 'fd33505f194d564d32fd4bf7059e759ceb9aeb9f49580fdca43dc442784a2778', 'js/nuclear-studio-workspace.js': '088ad977b615c653e2524ff81ac08cedaf7156ca861d965e570eb7e3230a1bff', 'js/nuclide-chart.js': 'f3bcc3aae8d7d2222b191e6f65d3b9a17402945993db095ed44ea472dee77368', 'js/periodic-table-core.js': 'f5954be65138e390acba35b66bf420b833d6399d95f55b8b9afce2936903e7f2', 'js/periodic-table.js': '7c431b5787224b8f8cb97a04be51a71d46173033343626c227f094b92fcdd7a1', 'js/physics.js': '55976fc84a09a467fa50b63c7f8a4111edc087293ff58df745cd97e84c7022f1', 'js/topic-navigation.js': 'ba4f3f88c98eefa3798822771d74f613a1daca5d70be5de97dd5a82dfea088fc', 'js/trap-design.js': 'ad3ff70e87cea4d0ad0b92e57242a0a54f75b08abdd3df5cf2d2e58f517ae9fb', 'js/trap-motion.js': 'd22510e2d37e3b4ff0c245a7be9d5b7822588c2e331e90026b84b56bdb69caf2', 'js/trap-zoo.js': '814057265abb307e375d53914c6cbc7e4f3e5c99a66132e1621bb568714c42e7', 'js/trap2d.js': '735178b81d361b93e6b6adb725320718bfac63866f13d0a0ffd742d0db27e778', 'js/trap3d.js': '0cc0a2e2a97046089f38ec49abf53584ab2f1b37eb0c3bd48b12c0a0a63c59d2', 'js/workbenches.js': 'd8fe5d2470824c125e89f4e494094cda378475fa3ca882e16ddfb7d9c1839c2c', 'js/zg-export.js': '4043e267dbf602fd7fd500fa92ceea4bf7af515a5df137250ad2a79cbe5bc310', 'js/zg-ui.js': '24b1e6d07b7ef346aca53909de23b60f59a5f2439b2b4f48f29bddbbcf39a874', 'lab-panel/index.html': 'd987bc88a4996f54a04c5d529b399f6c85826ec489b1a8df5450d1c949187f48', 'lab/index.html': 'f8611d8350fa058c976d23156e9183bcebd27de2337d02d95e7385bedc6ff85b', 'zh-hans/games/index.html': '9987b02d45ff5c8197ca626ce04f9b9a9ed13719f624305ec260973e2a674a78', 'zh-hans/lab-panel/index.html': '663c681126be8e5731eb4d1f88df9c8ff8ffdc70a1a898a31f68b9802d6d7cb9', 'zh-hans/lab/index.html': 'e2a13ec31b61db9af4e751f45c44b10abbc800166d7f8b554851964aab534e2e'}
def assert_site(read,names):
    if set(names)!=set(EXPECTED) or any(sha(read(n))!=h for n,h in EXPECTED.items()):
        raise ValueError("AME update differs from pinned release")
def validate(z):
    infos = z.infolist()
    names = [i.filename for i in infos]
    if len(set(names)) != len(names) or "manifest.json" not in names:
        raise ValueError("Duplicate entries or missing manifest")
    if sum(i.file_size for i in infos) > MAX_TOTAL + 5_000_000:
        raise ValueError("Oversized ZIP")
    if any(i.file_size > MAX_FILE or i.is_dir() or
           stat.S_ISLNK(i.external_attr >> 16) for i in infos):
        raise ValueError("Unexpected ZIP entry type or size")
    m = json.loads(z.read("manifest.json"))
    if m.get("schema") != 1 or m.get("base") != BASE or not re.fullmatch(
            r"[0-9a-f]{40}", m.get("source_commit", "")):
        raise ValueError("Invalid manifest")
    if m["source_commit"]!="50781dbe6d429bcef32fa15ccb14e5774d6ac25a":
        raise ValueError("Expected the 50781db covariance release. Check the selected site.zip.")
    files = m["files"]
    if set(names) != {"manifest.json"} | {"site/" + r for r in files}:
        raise ValueError("Manifest entries do not match ZIP")
    for rel, digest in files.items():
        safe_name(rel)
        payload = z.read("site/" + rel)
        if PurePosixPath(rel).suffix.lower() in TEXT and payload.startswith(b"\x1f\x8b"):
            raise ValueError("Unexpected gzip public file: " + rel)
        if sha(payload) != digest:
            raise ValueError("Manifest hash mismatch: " + rel)
    assert_site(lambda rel: z.read("site/" + rel), files)
    return m

def locate():
    if pwd.getpwuid(os.getuid()).pw_name != "zgexy":
        raise ValueError("Unexpected JYU account")
    home = Path.home().resolve()
    candidates = [Path("/wwwhome/home/zgexy/public_html"),
                  Path("/autowebhome/home/zgexy/public_html"),
                  Path("/wwwhome" + str(home) + "/html"),
                  Path("/wwwhome" + str(home) + "/public_html"),
                  home / "www", home / "public_html"]
    roots = {p.resolve() for p in candidates if
             (p/"lab/index.html").is_file() and (p/"daily/index.html").is_file()}
    if len(roots) != 1:
        raise ValueError("Expected one JYU webroot; found " + str(roots))
    root = roots.pop()
    if root == home or root in home.parents:
        raise ValueError("Unsafe backup location")
    return root, home

def target(root, rel):
    p = root.joinpath(*safe_name(rel).parts)
    if p.resolve() != p or root not in p.parents:
        raise ValueError("Symlink or escaped target: " + rel)
    for parent in p.parents:
        if parent == root:
            break
        if parent.exists() and not parent.is_dir():
            raise ValueError("Parent is not directory: " + rel)
    if p.exists() and (not p.is_file() or p.stat().st_uid != os.getuid()):
        raise ValueError("Not an owned regular file: " + rel)
    return p

def stored(p):
    return p.read_bytes() if p.exists() else None

# JYU returns Content-Encoding gzip for these particular URLs even for
# identity requests. The two chart files contain base64 text inside JSON.
# Transport compression wraps the entire JSON document once.
GZIP_PATHS = frozenset({
    "data/chart-states2026-excited.json",
    "data/chart-states2026-ground.json",
    "data/examples/nudat3/example-guides.json",
    "data/examples/nudat3/mass-filter-recipes.json",
    "data/examples/nudat3/primary-evaluated-manifest.json",
    "data/examples/nudat3/scientific-presets.json",
    "data/ame2026.json", "data/ame2026-reactions.json",
    "data/nubase2026.json", "data/nuclear-states2026.json",
})

def plan(root, z, manifest):
    # Preserve the existing storage format of each compressed university asset.
    changes = []
    for rel, digest in sorted(manifest["files"].items()):
        p = target(root, rel)
        old = stored(p)
        was_gzip=bool(old and old.startswith(b"\x1f\x8b"))
        packed=rel in GZIP_PATHS if rel.endswith(".json") else was_gzip
        if old is not None and packed==was_gzip:
            if sha(http_payload(old,"gzip") if packed else old)==digest:
                continue
        data=z.read("site/"+rel)
        if packed:
            data=gzip.compress(data,compresslevel=7,mtime=0)
        changes.append({"path": rel, "old": sha(old) if old is not None else None,
                        "new": sha(data), "decoded": digest, "gzip": packed,
                        "old_bytes": len(old) if old is not None else 0,
                        "new_bytes": len(data),
                        "mode": stat.S_IMODE(p.stat().st_mode) if old is not None else 0o644})
    # Reduce quota pressure without overwriting existing files in place.
    # Perform shrinking replacements first; then other replacements and new files.
    changes.sort(key=lambda r: (r["new_bytes"] >= r["old_bytes"],
                               r["old"] is None,
                               r["new_bytes"] - r["old_bytes"], r["path"]))
    return changes

def storage_requirements(rows, block=1):
    """Estimate extra payload allocation for sequential atomic replacement.

    This is not a quota API: filesystem metadata, directory creation, NFS
    allocation policy and other writers can require additional space.
    """
    if not isinstance(block, int) or block < 1:
        raise ValueError("Invalid allocation block size")
    rounded = lambda size: ((size + block - 1) // block) * block
    net = peak = 0
    for row in rows:
        new, old = rounded(row["new_bytes"]), rounded(row["old_bytes"])
        peak = max(peak, net + new)  # temporary file coexists with old file
        net += new - old
    return {"new_files": sum(r["old"] is None for r in rows),
            "old_bytes": sum(r["old_bytes"] for r in rows),
            "new_bytes": sum(r["new_bytes"] for r in rows),
            "net_allocated_estimate": net, "peak_extra_estimate": peak,
            "block": block}

def report_quota():
    """Report the server's own user quota; never assume df free is user headroom."""
    try:
        p = subprocess.run(["quota", "-s"], text=True, capture_output=True, timeout=20)
        print("SERVER USER QUOTA (home and web filesystems):", flush=True)
        print((p.stdout or p.stderr or "No quota output").strip(), flush=True)
        if p.returncode:
            print("Quota command exit:", p.returncode, flush=True)
    except (OSError, subprocess.SubprocessError) as exc:
        print("Quota unavailable:", str(exc), flush=True)

def material(z, row):
    b=z.read("site/" + row["path"])
    return gzip.compress(b,compresslevel=7,mtime=0) if row["gzip"] else b

def atomic(root, rel, expected, data, mode):
    p = target(root, rel)
    old = stored(p)
    if (sha(old) if old is not None else None) != expected:
        raise ValueError("Concurrent change: " + rel)
    if data is None:
        p.unlink()
        return
    # Create only missing directory components; keep all existing permissions.
    missing = []
    par = p.parent
    while not par.exists():
        missing.append(par)
        par = par.parent
    for d in reversed(missing):
        d.mkdir(mode=0o755)
        os.chmod(d, 0o755)
    fd, tmp = tempfile.mkstemp(prefix=".jyu-sync-", dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno()); os.fchmod(f.fileno(), mode)
        check = stored(p)
        if (sha(check) if check is not None else None) != expected:
            raise ValueError("Concurrent change: " + rel)
        if expected is None:
            os.link(tmp, p)
        else:
            os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def verify_url(rel, digest, literal=False):
    path = rel if literal else (rel[:-len("index.html")] if rel.endswith("/index.html") or rel == "index.html" else rel)
    url = BASE + urllib.parse.quote(path, safe="/")
    for attempt in range(3):
        try:
            req = urllib.request.Request(url + "?jyucheck=" + str(time.time_ns()),
                  headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=30) as response:
                if not response.geturl().startswith(BASE):
                    raise ValueError("Unexpected redirect")
                blob = response.read(MAX_FILE+1)
                enc=response.headers.get("Content-Encoding")
                try:
                    body=http_payload(blob,enc)
                except (ValueError,OSError) as exc:
                    raise RuntimeError(f"{exc}. Content-Encoding={enc!r}, received={len(blob)}, first bytes={blob[:4].hex()}") from exc
                if len(blob)>MAX_FILE or sha(body) != digest:
                    raise ValueError("HTTPS content mismatch: expected SHA-256 " + digest + ", received " + sha(body) + ", bytes=" + str(len(body)) + ", Content-Encoding=" + str(response.headers.get("Content-Encoding")))
            return
        except Exception as exc:
            if attempt == 2:
                raise RuntimeError(rel + ": " + str(exc)) from exc
            time.sleep(2)

def verify_all(root, manifest, check_http=True):
    files = manifest["files"]
    for rel, digest in files.items():
        b = stored(target(root, rel))
        if b and rel.endswith(".json") and b.startswith(b"\x1f\x8b") != (rel in GZIP_PATHS):
            raise ValueError("JYU JSON storage encoding mismatch: "+rel)
        if b and b.startswith(b"\x1f\x8b"):b=http_payload(b,"gzip")
        if b is None or sha(b) != digest:
            raise ValueError("Disk readback mismatch: " + rel)
    print("Disk verified:", len(files), "files", flush=True)
    if check_http:
        # All manifest bytes are verified on disk; these functional endpoints are also verified via HTTPS.
        critical=[n for n in files if n.endswith('.json') or n.startswith('CoN_PT/') or n in ('js/nuclide-chart.js','js/periodic-table.js','js/nuclear-reference-evidence.js','js/ame-display-precision.js','data/ame2026.json','data/ame2026-mass-full.txt','data/ame2026-reactions.json','data/ame2026-covariance.bin','data/chart-states2026-ground.json','data/chart-states2026-excited.json','js/physics.js','data/nubase2026.json','data/nuclear-states2026.json','data/periodic-table.json')]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda p: verify_url(p,files[p]),critical))
        print("HTTPS verified",len(critical))
def restore(root, backup, rows):
    errors = []
    for row in reversed(rows):
        rel = row["path"]
        try:
            current = stored(target(root, rel))
            current_sha = sha(current) if current is not None else None
            if current_sha == row["old"]:
                continue
            if current_sha != row["new"]:
                raise ValueError("Concurrent edit; left untouched")
            data = (backup/"original"/rel).read_bytes() if row["old"] else None
            if data is not None and sha(data) != row["old"]:
                raise ValueError("Backup hash mismatch")
            atomic(root, rel, row["new"], data, row["mode"])
        except Exception as e:
            errors.append(rel + ": " + str(e))
    if errors:
        raise RuntimeError("ROLLBACK INCOMPLETE:\n" + "\n".join(errors))

def deploy(root, home, z, m, action, verify=verify_all):
    rows = plan(root, z, m)
    print("Source commit:", m["source_commit"], flush=True)
    print("Webroot:", root, flush=True)
    print("Manifest files:", len(m["files"]), "changed/new:", len(rows), flush=True)
    fs = os.statvfs(root)
    # NFS f_frsize/f_bsize describe filesystem accounting or I/O units;
    # neither is a reliable per-file quota allocation unit.
    req = storage_requirements(rows, 1)
    print("WEB PAYLOAD ESTIMATE (logical bytes, not measured quota):", json.dumps(req, sort_keys=True), flush=True)
    for assumed_block in (512, 4096, 16384, 65536):
        print("WEB ALLOCATION SCENARIO (assumed block, not quota prediction):", json.dumps(storage_requirements(rows, assumed_block), sort_keys=True), flush=True)
    print("Reported filesystem units (NOT per-file allocation):", fs.f_frsize, fs.f_bsize, flush=True)
    print("Web filesystem free bytes (not user quota):", shutil.disk_usage(root).free, flush=True)
    print("The quota limit must accommodate net growth and temporary replacements; estimate excludes metadata and concurrent writes.", flush=True)
    block=max(4096,fs.f_frsize or 4096)
    need=storage_requirements(rows,block)["peak_extra_estimate"]
    backup_need=sum(((r["old_bytes"]+block-1)//block)*block for r in rows)
    shared=root.stat().st_dev==home.stat().st_dev
    print("JYU estimated backup and peak web bytes:",backup_need,need,"shared filesystem:",shared,flush=True)
    if action=="--apply" and rows:
        if (shutil.disk_usage(home).free < backup_need+(need if shared else 0) or
                shutil.disk_usage(root).free < need):
            raise OSError("JYU filesystem space insufficient. No backup or public replacement started.")
    if action == "--preview":
        for row in rows:
            print(("NEW " if row["old"] is None else "UPDATE ") + row["path"] + (" [gzip]" if row["gzip"] else " [identity]"), flush=True)
        print("PREVIEW COMPLETE: no public files written.", flush=True)
        return
    if action == "--verify":
        verify(root, m)
        print("VERIFIED:", m["source_commit"], flush=True)
        return
    if not rows:
        verify(root, m)
        print("UP TO DATE AND VERIFIED:", m["source_commit"], flush=True)
        return
    backup_bytes = req["old_bytes"]
    print('APPLY PREFLIGHT: backup bytes required:', backup_bytes, 'filesystem free bytes:', shutil.disk_usage(home).free, flush=True)
    print('APPLY STAGE 1: create private backup (filesystem free space does not establish user quota)', flush=True)
    backup = Path(tempfile.mkdtemp(prefix="jyu-full-backup-", dir=home))
    print("Private backup:", backup, flush=True)
    for row in rows:
        if row["old"] is not None:
            b = stored(target(root, row["path"]))
            if b is None or sha(b) != row["old"]:
                raise ValueError("Changed during backup: " + row["path"])
            p = backup/"original"/row["path"]
            p.parent.mkdir(parents=True, exist_ok=True)
            try:
                p.write_bytes(b)
            except OSError as exc:
                raise RuntimeError('Backup write failed: ' + row['path'] + ': ' + str(exc)) from exc
            if sha(p.read_bytes()) != row["old"]:
                raise ValueError("Backup readback failed")
    (backup/"manifest.json").write_text(json.dumps({"root": str(root), "rows": rows,
           "source_commit": m["source_commit"]}, indent=2))
    if shutil.disk_usage(root).free < need:
        raise OSError("JYU web space insufficient after backup. No public replacements started.")
    attempted = []
    stage = 'public file replacement'
    try:
        print('APPLY STAGE 2: replace public files', flush=True)
        for i, row in enumerate(rows, 1):
            if i == 1 or i % 100 == 0 or i == len(rows):
                print(f'APPLY PROGRESS: {i}/{len(rows)} {row["path"]}', flush=True)
            new = material(z, row)
            if sha(new) != row["new"]:
                raise ValueError("Prepared bytes changed")
            attempted.append(row)
            try:
                atomic(root, row["path"], row["old"], new, row["mode"])
            except Exception as exc:
                raise RuntimeError('Public replacement failed: ' + row['path'] + ': ' + str(exc)) from exc
        stage = 'disk and HTTPS verification'
        print('APPLY STAGE 3: verify disk and HTTPS', flush=True)
        verify(root, m)
        (backup/"verified.txt").write_text("Verified disk and critical HTTPS endpoints\n")
    except BaseException as exc:
        print('APPLY FAILED at ' + stage + ': ' + str(exc), file=sys.stderr, flush=True)
        restore(root, backup, attempted)
        print("ROLLED BACK changed files:", backup, flush=True)
        raise
    print("PUBLISHED AND VERIFIED:", m["source_commit"], BASE, flush=True)

def remote(action, backup_name=None):
    import fcntl
    import signal
    os.umask(0o077)
    root, home = locate()
    lock = os.open(home/".jyu-full-sync.lock", os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW, 0o600)
    fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
    def interrupted(*args):
        raise InterruptedError("Interrupted")
    signal.signal(signal.SIGHUP, interrupted)
    signal.signal(signal.SIGTERM, interrupted)
    if action == "--rollback":
        if not backup_name or not re.fullmatch(r"jyu-full-backup-[a-zA-Z0-9_]+", backup_name):
            raise ValueError("Specify exact private backup directory basename")
        backup = home/backup_name
        if backup.resolve() != backup or not backup.is_dir():
            raise ValueError("Invalid backup directory")
        m = json.loads((backup/"manifest.json").read_text())
        if m["root"] != str(root):
            raise ValueError("Backup webroot mismatch")
        restore(root, backup, m["rows"])
        print("ROLLED BACK:", backup, flush=True)
        return
    report_quota()
    print("JYU server receiving package in memory", flush=True)
    data=sys.stdin.buffer.read(32*1024*1024+1)
    if len(data)>32*1024*1024:
        raise ValueError("Unexpected package size")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        m=validate(z)
        deploy(root,home,z,m,action)

def package_path():
    for path in (Path.cwd()/"site.zip", Path(__file__).resolve().with_name("site.zip"),
                 Path.home()/"Downloads"/"JYU-AME2026-Covariance"/"site.zip"):
        if path.is_file():
            return path
    raise FileNotFoundError("Run from the extracted JYU-AME2026-Covariance folder containing site.zip")

def self_test():
    path=package_path()
    print("JYU gzip repair | LOCAL read-only check",path,flush=True)
    with zipfile.ZipFile(path) as z:
        m=validate(z)
        total=sum(i.file_size for i in z.infolist())
    print("PASS",len(m["files"]),"files",total,"uncompressed bytes checked. No extraction or SSH.",flush=True)
    print("Source commit",m["source_commit"],flush=True)

def main():
    a = sys.argv[1:]
    if a in (["--self-test"],["--check-local"]):
        self_test(); return
    if len(a)>=2 and a[0]=="--remote":
        remote(a[1],a[2] if len(a)>2 else None); return
    if not a or a[0] not in ("--preview","--apply","--verify","--rollback"):
        raise ValueError("Use --preview|--apply|--verify [site.zip], or --rollback BACKUP_BASENAME")
    action=a[0]
    source=Path(__file__).read_text()
    args=["python3","-I","-u","-c",source,"--remote",action]
    ssh=["ssh","-T","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=15",
         "-o","ServerAliveInterval=20","-o","ForwardAgent=no","-o","ClearAllForwardings=yes",
         "zgexy@jalava.cc.jyu.fi"]
    if action=="--rollback":
        if len(a)!=2: raise ValueError("Specify backup basename")
        args.append(a[1])
        subprocess.run(ssh+[shlex.join(args)],stdin=subprocess.DEVNULL,check=True)
    else:
        archive=Path(a[1]) if len(a)>1 else package_path()
        with zipfile.ZipFile(archive) as z:
            m=validate(z)
        print("Local package verified:",m["source_commit"],flush=True)
        with archive.open("rb") as f:
            subprocess.run(ssh+[shlex.join(args)],stdin=f,check=True)

if __name__=="__main__":
    try: main()
    except subprocess.CalledProcessError as exc:
        sys.exit("STOPPED: subprocess exit status " + str(exc.returncode) + "; see preceding server diagnostics")
    except Exception as exc:
        sys.exit("STOPPED: "+str(exc))
